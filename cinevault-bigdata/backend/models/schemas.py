from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from enum import Enum


class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None


class UserLoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    user_id: str
    username: str
    email: str
    full_name: Optional[str] = None
    created_at: str


class MovieSearch(BaseModel):
    query: str = Field(..., min_length=1, max_length=100)
    page: int = Field(1, ge=1)


class MovieResponse(BaseModel):
    id: int
    title: str
    overview: str
    poster_path: Optional[str] = None
    release_date: Optional[str] = None
    vote_average: float
    genres: List[str] = []
    runtime: Optional[int] = None


class MovieSuggestion(BaseModel):
    id: int
    title: str
    poster_path: Optional[str] = None
    release_date: Optional[str] = None
    vote_average: float = 0.0


class VaultMovieResponse(BaseModel):
    id: int
    title: str
    overview: str = ""
    poster_path: Optional[str] = None
    release_date: Optional[str] = None
    vote_average: float = 0.0
    genres: List[str] = []
    runtime: Optional[int] = None
    saved_at: str


class ProfileMovieResponse(BaseModel):
    id: int
    title: str
    overview: str = ""
    poster_path: Optional[str] = None
    release_date: Optional[str] = None
    vote_average: float = 0.0
    genres: List[str] = []
    runtime: Optional[int] = None
    added_at: str


class RatingEnum(str, Enum):
    ONE = "1"
    TWO = "2"
    THREE = "3"
    FOUR = "4"
    FIVE = "5"


class MovieRatingRequest(BaseModel):
    movie_id: int
    rating: RatingEnum


class MovieReviewRequest(BaseModel):
    movie_id: int
    review_text: str = Field(..., min_length=1, max_length=1000)
    rating: RatingEnum


class WatchlistRequest(BaseModel):
    movie_id: int


class FavoriteRequest(BaseModel):
    movie_id: int


class WatchedRequest(BaseModel):
    movie_id: int
    watched_date: Optional[str] = None


class ActivityResponse(BaseModel):
    activity_id: str
    user_id: str
    movie_id: int
    activity_type: str
    timestamp: str
    rating: Optional[str] = None
    review: Optional[str] = None


class RecommendationResponse(BaseModel):
    movie_id: int
    title: str
    poster_path: Optional[str] = None
    score: float
    reason: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class HealthResponse(BaseModel):
    status: str
    hbase_connected: bool
    tmdb_available: bool
