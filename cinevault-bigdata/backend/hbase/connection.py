import os
import json
import logging
import socket
import time
from typing import List, Dict, Optional, Any
import happybase

logger = logging.getLogger(__name__)

HBASE_CONNECT_TIMEOUT_MS = int(os.getenv('HBASE_CONNECT_TIMEOUT_MS', 10000))
HBASE_OPERATION_TIMEOUT_MS = int(os.getenv('HBASE_OPERATION_TIMEOUT_MS', 30000))
HBASE_ADMIN_TIMEOUT_MS = int(os.getenv('HBASE_ADMIN_TIMEOUT_MS', 5000))
HBASE_CONNECT_RETRIES = int(os.getenv('HBASE_CONNECT_RETRIES', 12))
HBASE_CONNECT_RETRY_DELAY_S = int(os.getenv('HBASE_CONNECT_RETRY_DELAY_S', 5))
HBASE_DEGRADED_COOLDOWN_S = int(os.getenv('HBASE_DEGRADED_COOLDOWN_S', 60))


class HBaseConnection:
    _instance = None
    _connection = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(HBaseConnection, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._connection is None:
            self._connect()
    
    def _connect(self):
        hbase_host = os.getenv('HBASE_HOST', 'hbase')
        hbase_port = int(os.getenv('HBASE_PORT', 9090))

        for attempt in range(1, HBASE_CONNECT_RETRIES + 1):
            try:
                self._connection = happybase.Connection(
                    host=hbase_host,
                    port=hbase_port,
                    timeout=HBASE_OPERATION_TIMEOUT_MS,
                    autoconnect=False
                )
                self._connection.open()
                logger.info(f"Connected to HBase at {hbase_host}:{hbase_port}")
                return
            except Exception as e:
                logger.warning(
                    f"HBase not ready yet (attempt {attempt}/{HBASE_CONNECT_RETRIES}): {str(e)}"
                )
                if self._connection is not None:
                    try:
                        self._connection.close()
                    except Exception:
                        pass
                self._connection = None
                if attempt < HBASE_CONNECT_RETRIES:
                    time.sleep(HBASE_CONNECT_RETRY_DELAY_S)

    def get_connection(self):
        if self._connection is None:
            self._connect()
        return self._connection

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None

    def reset(self):
        """Drop the current connection so the next operation opens a fresh socket."""
        self.close()
    
    def is_connected(self) -> bool:
        """Check if Thrift endpoint is reachable without blocking on RPC calls."""
        hbase_host = os.getenv('HBASE_HOST', 'hbase')
        hbase_port = int(os.getenv('HBASE_PORT', 9090))
        try:
            with socket.create_connection(
                (hbase_host, hbase_port),
                timeout=HBASE_CONNECT_TIMEOUT_MS / 1000
            ):
                return True
        except OSError:
            return False


class HBaseTable:
    _degraded_until: float = 0.0
    
    def __init__(self, table_name: str):
        self.table_name = table_name
        self.connection = None
        self.table = None
        logger.info(f"Initialized HBase table helper for {table_name} (connection deferred)")

    @classmethod
    def _is_degraded(cls) -> bool:
        return time.time() < cls._degraded_until

    @classmethod
    def _mark_degraded(cls):
        cls._degraded_until = time.time() + HBASE_DEGRADED_COOLDOWN_S

    def _get_or_create_table(self):
        try:
            if self.connection is None:
                raise RuntimeError(f"Cannot initialize table {self.table_name}; HBase is unavailable")

            prev_timeout = self.connection.timeout
            self.connection.timeout = HBASE_ADMIN_TIMEOUT_MS
            try:
                tables = self.connection.tables()
            finally:
                self.connection.timeout = prev_timeout

            if self.table_name.encode() not in tables:
                logger.info(f"Creating table: {self.table_name}")
                families = self._get_families()
                self.connection.timeout = HBASE_ADMIN_TIMEOUT_MS
                try:
                    self.connection.create_table(self.table_name, families)
                finally:
                    self.connection.timeout = prev_timeout

            self.table = self.connection.table(self.table_name)
            logger.info(f"Got table: {self.table_name}")
        except Exception as e:
            logger.error(f"Error with table {self.table_name}: {str(e)}")
            self._mark_degraded()
            self.connection = None
            self.table = None
            return

    def _ensure_table(self):
        if self.table is not None:
            return

        if self._is_degraded():
            raise RuntimeError(f"HBase in degraded mode, skipping table {self.table_name}")

        self.connection = HBaseConnection().get_connection()
        if self.connection is None:
            self._mark_degraded()
            raise RuntimeError(f"HBase unavailable, cannot access table {self.table_name}")

        self._get_or_create_table()

        if self.table is None:
            raise RuntimeError(f"HBase table {self.table_name} unavailable after initialization")

    def _get_families(self) -> Dict[str, Dict]:
        if self.table_name == 'users':
            return {'profile': {}, 'preferences': {}}
        elif self.table_name == 'movies':
            return {'info': {}, 'metadata': {}}
        elif self.table_name == 'activities':
            return {'activity': {}}
        elif self.table_name == 'recommendations':
            return {'data': {}}
        
        return {'data': {}}
    
    def put(self, row_key: str, data: Dict[str, Any]):
        try:
            self._ensure_table()

            if self.table is None:
                logger.warning(f"Skipping put to {self.table_name} because table is unavailable")
                return False

            hbase_data = {}
            for key, value in data.items():
                if isinstance(value, dict):
                    for col_name, col_value in value.items():
                        col_key = f"{key}:{col_name}" if isinstance(key, str) else key
                        hbase_data[col_key.encode() if isinstance(col_key, str) else col_key] = \
                            json.dumps(col_value).encode() if not isinstance(col_value, bytes) else col_value
                else:
                    col_key = key.encode() if isinstance(key, str) else key
                    hbase_data[col_key] = \
                        json.dumps(value).encode() if not isinstance(value, bytes) else value

            row_key_bytes = row_key.encode() if isinstance(row_key, str) else row_key
            self.table.put(row_key_bytes, hbase_data)
            logger.debug(f"Put data to {self.table_name}:{row_key}")
            return True
        except RuntimeError as e:
            logger.warning(f"HBase unavailable during put: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Error putting data: {str(e)}")
            HBaseConnection().reset()
            self.connection = None
            self.table = None
            return False
    
    def get(self, row_key: str) -> Optional[Dict]:
        try:
            self._ensure_table()
            if self.table is None:
                logger.warning(f"Cannot get data from {self.table_name}; table unavailable")
                return None

            row_key_bytes = row_key.encode() if isinstance(row_key, str) else row_key
            data = self.table.row(row_key_bytes)
            
            if not data:
                return None
            
            result = {}
            for key, value in data.items():
                key_str = key.decode() if isinstance(key, bytes) else key
                try:
                    result[key_str] = json.loads(value.decode() if isinstance(value, bytes) else value)
                except json.JSONDecodeError:
                    result[key_str] = value.decode() if isinstance(value, bytes) else value
            
            return result
        except RuntimeError as e:
            logger.warning(f"HBase unavailable during get: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Error getting data: {str(e)}")
            HBaseConnection().reset()
            self.connection = None
            self.table = None
            return None
    
    def scan(self, row_prefix: Optional[str] = None, 
             row_start: Optional[str] = None,
             row_stop: Optional[str] = None,
             columns: Optional[List[str]] = None,
             limit: Optional[int] = None) -> List[Dict]:
        try:
            self._ensure_table()
            if self.table is None:
                logger.warning(f"Cannot scan {self.table_name}; table unavailable")
                return []

            results = []
            kwargs = {}
            
            if row_prefix:
                kwargs['row_prefix'] = row_prefix.encode() if isinstance(row_prefix, str) else row_prefix
            if row_start:
                kwargs['row_start'] = row_start.encode() if isinstance(row_start, str) else row_start
            if row_stop:
                kwargs['row_stop'] = row_stop.encode() if isinstance(row_stop, str) else row_stop
            if columns:
                kwargs['columns'] = [c.encode() if isinstance(c, str) else c for c in columns]
            if limit:
                kwargs['limit'] = limit
            
            count = 0
            for row_key, data in self.table.scan(**kwargs):
                row_dict = {'row_key': row_key.decode() if isinstance(row_key, bytes) else row_key}
                
                for key, value in data.items():
                    key_str = key.decode() if isinstance(key, bytes) else key
                    try:
                        row_dict[key_str] = json.loads(value.decode() if isinstance(value, bytes) else value)
                    except json.JSONDecodeError:
                        row_dict[key_str] = value.decode() if isinstance(value, bytes) else value
                
                results.append(row_dict)
                count += 1
                if limit and count >= limit:
                    break
            
            return results
        except RuntimeError as e:
            logger.warning(f"HBase unavailable during scan: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"Error scanning table: {str(e)}")
            HBaseConnection().reset()
            self.connection = None
            self.table = None
            return []
    
    def delete(self, row_key: str):
        try:
            self._ensure_table()
            if self.table is None:
                logger.warning(f"Cannot delete row from {self.table_name}; table unavailable")
                return False

            row_key_bytes = row_key.encode() if isinstance(row_key, str) else row_key
            self.table.delete(row_key_bytes)
            logger.debug(f"Deleted row from {self.table_name}:{row_key}")
            return True
        except RuntimeError as e:
            logger.warning(f"HBase unavailable during delete: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Error deleting row: {str(e)}")
            HBaseConnection().reset()
            self.connection = None
            self.table = None
            return False
    
    def increment(self, row_key: str, column: str, value: int = 1):
        try:
            self._ensure_table()
            if self.table is None:
                logger.warning(f"Cannot increment {self.table_name}; table unavailable")
                return False

            row_key_bytes = row_key.encode() if isinstance(row_key, str) else row_key
            column_bytes = column.encode() if isinstance(column, str) else column
            self.table.increment(row_key_bytes, column_bytes, value)
            return True
        except RuntimeError as e:
            logger.warning(f"HBase unavailable during increment: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Error incrementing: {str(e)}")
            HBaseConnection().reset()
            self.connection = None
            self.table = None
            return False


def create_tables() -> bool:
    try:
        connection = HBaseConnection().get_connection()
        if connection is None:
            logger.warning("HBase unavailable, skipping table creation")
            return False
        tables_config = {
            'users': {'profile': {}, 'preferences': {}},
            'movies': {'info': {}, 'metadata': {}},
            'activities': {'activity': {}},
            'recommendations': {'data': {}},
        }

        prev_timeout = connection.timeout
        connection.timeout = HBASE_ADMIN_TIMEOUT_MS
        try:
            existing = set(connection.tables())
        except Exception as e:
            logger.warning(f"Could not list HBase tables: {str(e)}")
            HBaseTable._mark_degraded()
            return False
        finally:
            connection.timeout = prev_timeout
        
        for table_name, families in tables_config.items():
            try:
                if table_name.encode() not in existing:
                    logger.info(f"Creating table: {table_name}")
                    connection.timeout = HBASE_ADMIN_TIMEOUT_MS
                    try:
                        connection.create_table(table_name, families)
                    finally:
                        connection.timeout = prev_timeout
                else:
                    logger.info(f"Table already exists: {table_name}")
            except Exception as e:
                logger.warning(f"Table creation error for {table_name}: {str(e)}")
                return False

        return True
    except Exception as e:
        logger.error(f"Error creating tables: {str(e)}")
        return False
