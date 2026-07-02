from fastapi import APIRouter, HTTPException, Query
from typing import List
from models.schemas import MovieResponse, MovieSearch, MovieSuggestion
from services.tmdb_service import TMDBService
from services.movie_service import MovieService

router = APIRouter(prefix="/api/movies", tags=["movies"])
tmdb_service = TMDBService()
movie_service = MovieService()


@router.post("/search", response_model=List[MovieResponse])
async def search_movies(search: MovieSearch):
    results = tmdb_service.search_movies(search.query, search.page)
    
    if not results:
        raise HTTPException(status_code=404, detail="No movies found")
    
    for movie_data in results:
        movie_service.cache_movie(movie_data)
    
    return [MovieResponse(**movie) for movie in results]


@router.get("/search", response_model=List[MovieResponse])
async def search_movies_query(query: str = Query(..., min_length=1), page: int = Query(1, ge=1)):
    results = tmdb_service.search_movies(query, page)
    
    if not results:
        raise HTTPException(status_code=404, detail="No movies found")
    
    for movie_data in results:
        movie_service.cache_movie(movie_data)
    
    return [MovieResponse(**movie) for movie in results]


@router.get("/search/suggest", response_model=List[MovieSuggestion])
async def search_movie_suggestions(
    query: str = Query(..., min_length=3),
    limit: int = Query(8, ge=1, le=20),
):
    results = tmdb_service.search_movies(query, page=1)

    suggestions = []
    for movie in results[:limit]:
        suggestions.append(MovieSuggestion(
            id=movie['id'],
            title=movie['title'],
            poster_path=movie.get('poster_path'),
            release_date=movie.get('release_date'),
            vote_average=movie.get('vote_average') or 0.0,
        ))

    return suggestions


@router.get("/trending/movies", response_model=List[MovieResponse])
async def get_trending_movies(time_window: str = Query("week"), page: int = Query(1, ge=1)):
    if time_window not in ["day", "week"]:
        raise HTTPException(status_code=400, detail="Invalid time_window")
    
    results = tmdb_service.get_trending_movies(time_window, page)
    
    if not results:
        raise HTTPException(status_code=404, detail="No trending movies found")
    
    for movie_data in results:
        movie_service.cache_movie(movie_data)
    
    return [MovieResponse(**movie) for movie in results]


@router.get("/trending", response_model=List[MovieResponse])
async def get_trending_week(page: int = Query(1, ge=1)):
    return await get_trending_movies("week", page)


@router.get("/{movie_id}", response_model=MovieResponse)
async def get_movie_details(movie_id: int):
    cached = movie_service.get_cached_movie(movie_id)
    if cached:
        return cached
    
    movie_data = tmdb_service.get_movie_details(movie_id)
    if not movie_data:
        raise HTTPException(status_code=404, detail="Movie not found")
    
    movie_service.cache_movie(movie_data)
    
    return MovieResponse(**movie_data)
