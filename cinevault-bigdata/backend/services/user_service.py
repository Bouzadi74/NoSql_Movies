import uuid
import logging
from datetime import datetime
from typing import Optional
from hbase.connection import HBaseTable
from hbase.auth import hash_password, verify_password, create_access_token
from models.schemas import UserResponse, UserRegisterRequest

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self):
        self.users_table = HBaseTable('users')
    
    def register(self, user_data: UserRegisterRequest) -> tuple[Optional[UserResponse], Optional[str]]:
        try:
            user_id = str(uuid.uuid4())

            existing = self._find_user_by_email(user_data.email)
            if existing:
                logger.warning(f"Email already registered: {user_data.email}")
                return None, "This email is already registered."

            hashed_password = hash_password(user_data.password)

            profile_data = {
                'profile:email': user_data.email,
                'profile:username': user_data.username,
                'profile:full_name': user_data.full_name or '',
                'profile:password_hash': hashed_password,
                'profile:created_at': datetime.utcnow().isoformat(),
            }

            preferences_data = {
                'preferences:favorite_genres': [],
                'preferences:language': 'en',
            }

            user_data_combined = {**profile_data, **preferences_data}

            if not self.users_table.put(user_id, user_data_combined):
                return None, "Database unavailable. Please try again later."

            email_index_key = f"email_index:{user_data.email}"
            if not self.users_table.put(email_index_key, {'profile:user_id': user_id}):
                return None, "Database unavailable. Please try again later."

            logger.info(f"User registered: {user_id}")

            return UserResponse(
                user_id=user_id,
                username=user_data.username,
                email=user_data.email,
                full_name=user_data.full_name,
                created_at=datetime.utcnow().isoformat()
            ), None
        except Exception as e:
            logger.error(f"Registration error: {str(e)}")
            return None, "Registration failed. Please try again."
    
    def login(self, email: str, password: str) -> Optional[tuple[UserResponse, str]]:
        try:
            user_id = self._find_user_id_by_email(email)
            if not user_id:
                logger.warning(f"Login attempt with non-existent email: {email}")
                return None
            
            user_data = self.users_table.get(user_id)
            if not user_data:
                return None
            
            stored_hash = user_data.get('profile:password_hash')
            if not verify_password(password, stored_hash):
                logger.warning(f"Failed login for user: {user_id}")
                return None
            
            token = create_access_token(user_id)
            
            response = UserResponse(
                user_id=user_id,
                username=user_data.get('profile:username'),
                email=user_data.get('profile:email'),
                full_name=user_data.get('profile:full_name'),
                created_at=user_data.get('profile:created_at')
            )
            
            logger.info(f"User logged in: {user_id}")
            return (response, token)
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            return None
    
    def get_user(self, user_id: str) -> Optional[UserResponse]:
        try:
            user_data = self.users_table.get(user_id)
            if not user_data:
                return None
            
            return UserResponse(
                user_id=user_id,
                username=user_data.get('profile:username'),
                email=user_data.get('profile:email'),
                full_name=user_data.get('profile:full_name'),
                created_at=user_data.get('profile:created_at')
            )
        except Exception as e:
            logger.error(f"Error getting user: {str(e)}")
            return None
    
    def _find_user_by_email(self, email: str) -> Optional[str]:
        try:
            email_index_key = f"email_index:{email}"
            index_data = self.users_table.get(email_index_key)
            if index_data:
                return index_data.get('profile:user_id')
            return None
        except Exception:
            return None
    
    def _find_user_id_by_email(self, email: str) -> Optional[str]:
        return self._find_user_by_email(email)
