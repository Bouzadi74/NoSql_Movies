from fastapi import APIRouter, HTTPException, Depends, Header
from typing import Optional
from models.schemas import (
    UserRegisterRequest, UserLoginRequest, UserResponse, TokenResponse
)
from services.user_service import UserService
from hbase.auth import decode_token

router = APIRouter(prefix="/api/users", tags=["users"])
user_service = UserService()


def get_current_user(authorization: Optional[str] = Header(None)) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        scheme, token = authorization.split()
        if scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="Invalid authentication scheme")
        
        user_id = decode_token(token)
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        return user_id
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid authorization header")


@router.post("/register", response_model=TokenResponse)
async def register(user_data: UserRegisterRequest):
    result, error = user_service.register(user_data)
    if error:
        raise HTTPException(status_code=400, detail=error)
    
    from hbase.auth import create_access_token
    token = create_access_token(result.user_id)
    
    return TokenResponse(
        access_token=token,
        user=result
    )


@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLoginRequest):
    result = user_service.login(credentials.email, credentials.password)
    if not result:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    user, token = result
    return TokenResponse(
        access_token=token,
        user=user
    )


@router.get("/profile/{user_id}", response_model=UserResponse)
async def get_profile(user_id: str):
    user = user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: str = Depends(get_current_user)):
    user = user_service.get_user(current_user)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user
