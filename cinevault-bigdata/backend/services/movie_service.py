import logging
import json
from typing import Optional
from hbase.connection import HBaseTable
from models.schemas import MovieResponse

logger = logging.getLogger(__name__)


class MovieService:
    def __init__(self):
        self.movies_table = HBaseTable('movies')
    
    def cache_movie(self, movie_data: dict) -> bool:
        try:
            movie_id = str(movie_data.get('id'))
            
            movie_entry = {
                'info:id': movie_data.get('id'),
                'info:title': movie_data.get('title'),
                'info:overview': movie_data.get('overview'),
                'info:poster_path': movie_data.get('poster_path'),
                'info:release_date': movie_data.get('release_date'),
                'info:vote_average': movie_data.get('vote_average'),
                'info:genres': json.dumps(movie_data.get('genres', [])),
                'info:runtime': movie_data.get('runtime'),
                'info:cached_at': str(json.dumps(movie_data))
            }
            
            if not self.movies_table.put(movie_id, movie_entry):
                logger.warning(f"Could not cache movie because HBase is unavailable: {movie_id}")
                return False
            logger.debug(f"Cached movie: {movie_id}")
            return True
        except Exception as e:
            logger.error(f"Error caching movie: {str(e)}")
            return False
    
    def get_cached_movie(self, movie_id: int) -> Optional[MovieResponse]:
        try:
            movie_id_str = str(movie_id)
            movie_data = self.movies_table.get(movie_id_str)
            
            if not movie_data:
                return None
            
            try:
                genres = json.loads(movie_data.get('info:genres', '[]'))
            except:
                genres = []
            
            return MovieResponse(
                id=movie_data.get('info:id'),
                title=movie_data.get('info:title'),
                overview=movie_data.get('info:overview'),
                poster_path=movie_data.get('info:poster_path'),
                release_date=movie_data.get('info:release_date'),
                vote_average=movie_data.get('info:vote_average'),
                genres=genres,
                runtime=movie_data.get('info:runtime')
            )
        except Exception as e:
            logger.error(f"Error getting cached movie: {str(e)}")
            return None
    
    def is_movie_cached(self, movie_id: int) -> bool:
        try:
            return self.get_cached_movie(movie_id) is not None
        except Exception:
            return False
