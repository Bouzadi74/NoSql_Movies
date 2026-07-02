from fastapi import APIRouter, HTTPException, Depends, Header
from typing import List, Optional
from models.schemas import (
    WatchlistRequest, WatchedRequest, MovieRatingRequest,
    MovieReviewRequest, ActivityResponse, FavoriteRequest, VaultMovieResponse,
    ProfileMovieResponse,
)
from services.activity_service import ActivityService
from services.movie_service import MovieService
from services.tmdb_service import TMDBService
from hbase.auth import decode_token

router = APIRouter(prefix="/api/activity", tags=["activity"])
activity_service = ActivityService()
movie_service = MovieService()
tmdb_service = TMDBService()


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


@router.post("/watchlist")
async def add_to_watchlist(data: WatchlistRequest, current_user: str = Depends(get_current_user)):
    activity_service._ensure_movie_cached(data.movie_id, movie_service, tmdb_service)
    success = activity_service.add_to_watchlist(current_user, data.movie_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to add to watchlist")
    
    return {"message": "Added to watchlist", "movie_id": data.movie_id}


@router.post("/favorites")
async def add_to_favorites(data: FavoriteRequest, current_user: str = Depends(get_current_user)):
    activity_service._ensure_movie_cached(data.movie_id, movie_service, tmdb_service)
    success = activity_service.add_to_favorites(current_user, data.movie_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to save to vault")

    return {"message": "Saved to vault", "movie_id": data.movie_id}


@router.delete("/favorites/{movie_id}")
async def remove_from_favorites(movie_id: int, current_user: str = Depends(get_current_user)):
    success = activity_service.remove_from_favorites(current_user, movie_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to remove from vault")

    return {"message": "Removed from vault", "movie_id": movie_id}


@router.get("/vault", response_model=List[VaultMovieResponse])
async def get_user_vault(current_user: str = Depends(get_current_user)):
    return activity_service.get_user_vault(current_user, movie_service, tmdb_service)


@router.get("/favorites", response_model=List[VaultMovieResponse])
async def get_user_favorites(current_user: str = Depends(get_current_user)):
    return activity_service.get_user_vault(current_user, movie_service, tmdb_service)


@router.post("/watched")
async def mark_as_watched(data: WatchedRequest, current_user: str = Depends(get_current_user)):
    activity_service._ensure_movie_cached(data.movie_id, movie_service, tmdb_service)
    success = activity_service.add_watched(current_user, data.movie_id, data.watched_date)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to mark as watched")
    
    return {"message": "Marked as watched", "movie_id": data.movie_id}


@router.post("/rate")
async def rate_movie(data: MovieRatingRequest, current_user: str = Depends(get_current_user)):
    activity_service._ensure_movie_cached(data.movie_id, movie_service, tmdb_service)
    success = activity_service.add_rating(current_user, data.movie_id, data.rating)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to rate movie")
    
    return {"message": "Movie rated", "movie_id": data.movie_id, "rating": data.rating}


@router.post("/review")
async def review_movie(data: MovieReviewRequest, current_user: str = Depends(get_current_user)):
    activity_service._ensure_movie_cached(data.movie_id, movie_service, tmdb_service)
    success = activity_service.add_review(current_user, data.movie_id, data.review_text, data.rating)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to add review")
    
    return {"message": "Review added", "movie_id": data.movie_id}


@router.get("/user/{user_id}", response_model=List[ActivityResponse])
async def get_user_activities(user_id: str, activity_type: Optional[str] = None, limit: int = 50):
    activities = activity_service.get_user_activities(user_id, activity_type, limit)
    return activities


@router.get("/user/{user_id}/{activity_type}", response_model=List[ActivityResponse])
async def get_user_activities_by_type(user_id: str, activity_type: str, limit: int = 50):
    activities = activity_service.get_user_activities(user_id, activity_type, limit)
    return activities


@router.get("/watchlist", response_model=List[ProfileMovieResponse])
async def get_user_watchlist(current_user: str = Depends(get_current_user), limit: int = 50):
    return activity_service.get_user_profile_movies(
        current_user, "watchlist", movie_service, tmdb_service, limit
    )


@router.get("/watched", response_model=List[ProfileMovieResponse])
async def get_user_watched(current_user: str = Depends(get_current_user), limit: int = 50):
    return activity_service.get_user_profile_movies(
        current_user, "watched", movie_service, tmdb_service, limit
    )


@router.get("/history")
async def get_user_history(current_user: str = Depends(get_current_user), limit: int = 50):
    activities = activity_service.get_user_activities(current_user, None, limit)
    return activities
