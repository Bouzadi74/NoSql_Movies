from fastapi import APIRouter, HTTPException, Depends, Header
from typing import List, Optional
from models.schemas import RecommendationResponse
from recommender.engine import RecommendationEngine
from services.movie_service import MovieService
from services.tmdb_service import TMDBService
from hbase.auth import decode_token

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])
recommender = RecommendationEngine()
movie_service = MovieService()
tmdb_service = TMDBService()


def _enrich_recommendations(recommendations: List[RecommendationResponse]) -> List[RecommendationResponse]:
    enriched = []
    for rec in recommendations:
        movie = movie_service.get_cached_movie(rec.movie_id)
        if not movie:
            movie_data = tmdb_service.get_movie_details(rec.movie_id)
            if movie_data:
                movie_service.cache_movie(movie_data)
                movie = movie_service.get_cached_movie(rec.movie_id)

        enriched.append(RecommendationResponse(
            movie_id=rec.movie_id,
            title=movie.title if movie else rec.title,
            poster_path=movie.poster_path if movie else rec.poster_path,
            score=rec.score,
            reason=rec.reason,
        ))
    return enriched


def _tmdb_fallback_for_user(user_id: str, limit: int) -> List[RecommendationResponse]:
    seeds = recommender._get_user_movie_scores(user_id)
    already_seen = set(seeds.keys())
    fallback = []
    seen = set()

    for seed_movie, seed_score in sorted(seeds.items(), key=lambda x: x[1], reverse=True)[:5]:
        for movie_data in tmdb_service.get_movie_recommendations(seed_movie):
            movie_id = movie_data.get('id')
            if not movie_id or movie_id in already_seen or movie_id in seen:
                continue

            movie_service.cache_movie(movie_data)
            seen.add(movie_id)
            fallback.append(RecommendationResponse(
                movie_id=movie_id,
                title=movie_data.get('title') or f"Movie {movie_id}",
                poster_path=movie_data.get('poster_path'),
                score=round(1.0 + (seed_score * 0.15), 3),
                reason="Recommended because it is similar to movies you watched or liked",
            ))

            if len(fallback) >= limit:
                return fallback

    return fallback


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


@router.get("/me/personalized", response_model=List[RecommendationResponse])
async def get_personalized_recommendations(limit: int = 12, current_user: str = Depends(get_current_user)):
    recommendations = recommender.recommend_for_user(current_user, limit)
    if len(recommendations) < limit:
        existing = {rec.movie_id for rec in recommendations}
        for rec in _tmdb_fallback_for_user(current_user, limit - len(recommendations)):
            if rec.movie_id not in existing:
                recommendations.append(rec)
                existing.add(rec.movie_id)

    return _enrich_recommendations(recommendations[:limit])


@router.get("/similar-users/me")
async def get_similar_users(limit: int = 10, current_user: str = Depends(get_current_user)):
    similar_users = recommender.get_similar_users(current_user, limit)

    return {
        "similar_users": [
            {"user_id": uid, "similarity_score": score}
            for uid, score in similar_users
        ]
    }


@router.get("/{movie_id}", response_model=List[RecommendationResponse])
async def get_recommendations(movie_id: int, limit: int = 10, current_user: str = Depends(get_current_user)):
    recommendations = recommender.recommend_for_movie(movie_id, current_user, limit)
    return _enrich_recommendations(recommendations)


@router.get("/", response_model=List[RecommendationResponse])
async def get_recommendations_for_movie(movie_id: int, limit: int = 10, current_user: str = Depends(get_current_user)):
    recommendations = recommender.recommend_for_movie(movie_id, current_user, limit)
    return _enrich_recommendations(recommendations)

