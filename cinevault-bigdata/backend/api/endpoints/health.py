from fastapi import APIRouter, HTTPException
from models.schemas import HealthResponse
from hbase.connection import HBaseConnection

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    try:
        hbase_conn = HBaseConnection()
        hbase_connected = hbase_conn.is_connected()
        
        return HealthResponse(
            status="healthy",
            hbase_connected=hbase_connected,
            tmdb_available=True
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/api/info")
async def get_info():
    return {
        "name": "CineVault BigData API",
        "version": "1.0.0",
        "description": "Letterboxd-inspired movie tracking platform with BigData recommendations"
    }
