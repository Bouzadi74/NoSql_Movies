import os
import logging
from typing import List, Optional
import requests

logger = logging.getLogger(__name__)

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
TMDB_BASE_URL = os.getenv("TMDB_BASE_URL", "https://api.themoviedb.org/3")


class TMDBService:
    def __init__(self):
        self.api_key = TMDB_API_KEY
        self.base_url = TMDB_BASE_URL
        self.image_base_url = "https://image.tmdb.org/t/p/w500"
        
        if not self.api_key:
            logger.warning("TMDB API key not configured")
    
    def _make_request(self, endpoint: str, params: Optional[dict] = None) -> Optional[dict]:
        if not self.api_key:
            logger.error("TMDB API key not configured")
            return None
        
        try:
            url = f"{self.base_url}{endpoint}"
            if params is None:
                params = {}
            
            params['api_key'] = self.api_key
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"TMDB API error: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Error parsing TMDB response: {str(e)}")
            return None
    
    def search_movies(self, query: str, page: int = 1) -> List[dict]:
        try:
            data = self._make_request('/search/movie', {
                'query': query,
                'page': page
            })
            
            if not data:
                return []
            
            results = []
            for movie in data.get('results', []):
                results.append({
                    'id': movie.get('id'),
                    'title': movie.get('title'),
                    'overview': movie.get('overview'),
                    'poster_path': movie.get('poster_path'),
                    'release_date': movie.get('release_date'),
                    'vote_average': movie.get('vote_average'),
                    'genres': [],
                })
            
            return results
        except Exception as e:
            logger.error(f"Search error: {str(e)}")
            return []
    
    def get_movie_details(self, movie_id: int) -> Optional[dict]:
        try:
            data = self._make_request(f'/movie/{movie_id}')
            
            if not data:
                return None
            
            genres = [g.get('name') for g in data.get('genres', [])]
            
            return {
                'id': data.get('id'),
                'title': data.get('title'),
                'overview': data.get('overview'),
                'poster_path': data.get('poster_path'),
                'release_date': data.get('release_date'),
                'vote_average': data.get('vote_average'),
                'runtime': data.get('runtime'),
                'genres': genres,
            }
        except Exception as e:
            logger.error(f"Get details error: {str(e)}")
            return None

    def get_movie_recommendations(self, movie_id: int, page: int = 1) -> List[dict]:
        try:
            data = self._make_request(f'/movie/{movie_id}/recommendations', {
                'page': page
            })

            if not data:
                return []

            results = []
            for movie in data.get('results', []):
                results.append({
                    'id': movie.get('id'),
                    'title': movie.get('title'),
                    'overview': movie.get('overview') or '',
                    'poster_path': movie.get('poster_path'),
                    'release_date': movie.get('release_date'),
                    'vote_average': movie.get('vote_average') or 0.0,
                    'genres': [],
                })

            return results
        except Exception as e:
            logger.error(f"TMDB recommendations error: {str(e)}")
            return []
    
    def get_trending_movies(self, time_window: str = "week", page: int = 1) -> List[dict]:
        try:
            data = self._make_request(f'/trending/movie/{time_window}', {
                'page': page
            })
            
            if not data:
                return []
            
            results = []
            for movie in data.get('results', []):
                results.append({
                    'id': movie.get('id'),
                    'title': movie.get('title'),
                    'overview': movie.get('overview'),
                    'poster_path': movie.get('poster_path'),
                    'release_date': movie.get('release_date'),
                    'vote_average': movie.get('vote_average'),
                    'genres': [],
                })
            
            return results
        except Exception as e:
            logger.error(f"Trending error: {str(e)}")
            return []
    
    def get_poster_url(self, poster_path: Optional[str]) -> Optional[str]:
        if not poster_path:
            return None
        return f"{self.image_base_url}{poster_path}"
