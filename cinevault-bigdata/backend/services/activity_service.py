import uuid
import logging
from datetime import datetime
from typing import List, Optional
from hbase.connection import HBaseTable
from models.schemas import ActivityResponse, RatingEnum

logger = logging.getLogger(__name__)


class ActivityService:
    def __init__(self):
        self.activities_table = HBaseTable('activities')

    def _get_movie_metadata(self, movie_id: int, movie_service, tmdb_service):
        movie = movie_service.get_cached_movie(movie_id)
        if movie:
            return movie

        movie_data = tmdb_service.get_movie_details(movie_id)
        if movie_data:
            movie_service.cache_movie(movie_data)
            return movie_service.get_cached_movie(movie_id)

        return None

    def _ensure_movie_cached(self, movie_id: int, movie_service, tmdb_service) -> None:
        try:
            if not movie_service.is_movie_cached(movie_id):
                movie_data = tmdb_service.get_movie_details(movie_id)
                if movie_data:
                    movie_service.cache_movie(movie_data)
        except Exception as e:
            logger.warning(f"Could not warm movie cache for {movie_id}: {str(e)}")
    
    def add_watched(self, user_id: str, movie_id: int, watched_date: Optional[str] = None) -> bool:
        try:
            activity_id = str(uuid.uuid4())
            watched_date = watched_date or datetime.utcnow().isoformat()
            
            row_key = f"{user_id}_{movie_id}_{watched_date}"
            
            activity_data = {
                'activity:activity_id': activity_id,
                'activity:user_id': user_id,
                'activity:movie_id': str(movie_id),
                'activity:activity_type': 'watched',
                'activity:timestamp': datetime.utcnow().isoformat(),
                'activity:watched_date': watched_date,
            }
            
            if not self.activities_table.put(row_key, activity_data):
                logger.warning(f"HBase write failed for watched: {user_id} - {movie_id}")
                return False
            logger.info(f"Added watched activity: {user_id} - {movie_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding watched activity: {str(e)}")
            return False
    
    def add_rating(self, user_id: str, movie_id: int, rating: RatingEnum) -> bool:
        try:
            activity_id = str(uuid.uuid4())
            timestamp = datetime.utcnow().isoformat()
            row_key = f"{user_id}_{movie_id}_rating_{timestamp}"
            
            activity_data = {
                'activity:activity_id': activity_id,
                'activity:user_id': user_id,
                'activity:movie_id': str(movie_id),
                'activity:activity_type': 'rated',
                'activity:timestamp': timestamp,
                'activity:rating': str(rating),
            }
            
            if not self.activities_table.put(row_key, activity_data):
                logger.warning(f"HBase write failed for rating: {user_id} - {movie_id}")
                return False
            logger.info(f"Added rating: {user_id} - {movie_id} - {rating}")
            return True
        except Exception as e:
            logger.error(f"Error adding rating: {str(e)}")
            return False
    
    def add_review(self, user_id: str, movie_id: int, review_text: str, rating: RatingEnum) -> bool:
        try:
            activity_id = str(uuid.uuid4())
            timestamp = datetime.utcnow().isoformat()
            row_key = f"{user_id}_{movie_id}_review_{timestamp}"
            
            activity_data = {
                'activity:activity_id': activity_id,
                'activity:user_id': user_id,
                'activity:movie_id': str(movie_id),
                'activity:activity_type': 'reviewed',
                'activity:timestamp': timestamp,
                'activity:rating': str(rating),
                'activity:review': review_text,
            }
            
            if not self.activities_table.put(row_key, activity_data):
                logger.warning(f"HBase write failed for review: {user_id} - {movie_id}")
                return False
            logger.info(f"Added review: {user_id} - {movie_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding review: {str(e)}")
            return False
    
    def add_to_watchlist(self, user_id: str, movie_id: int) -> bool:
        try:
            activity_id = str(uuid.uuid4())
            timestamp = datetime.utcnow().isoformat()
            row_key = f"{user_id}_{movie_id}_watchlist_{timestamp}"

            activity_data = {
                'activity:activity_id': activity_id,
                'activity:user_id': user_id,
                'activity:movie_id': str(movie_id),
                'activity:activity_type': 'watchlist',
                'activity:timestamp': timestamp,
            }

            if not self.activities_table.put(row_key, activity_data):
                logger.warning(f"HBase write failed for watchlist: {user_id} - {movie_id}")
                return False
            logger.info(f"Added to watchlist: {user_id} - {movie_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding to watchlist: {str(e)}")
            return False

    def add_to_favorites(self, user_id: str, movie_id: int) -> bool:
        try:
            row_key = f"{user_id}_{movie_id}_favorite"
            existing = self.activities_table.get(row_key)
            if existing:
                return True

            timestamp = datetime.utcnow().isoformat()
            activity_data = {
                'activity:activity_id': str(uuid.uuid4()),
                'activity:user_id': user_id,
                'activity:movie_id': str(movie_id),
                'activity:activity_type': 'favorite',
                'activity:timestamp': timestamp,
            }

            if not self.activities_table.put(row_key, activity_data):
                logger.warning(f"HBase write failed for vault: {user_id} - {movie_id}")
                return False
            logger.info(f"Added to vault: {user_id} - {movie_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding to vault: {str(e)}")
            return False

    def remove_from_favorites(self, user_id: str, movie_id: int) -> bool:
        try:
            row_key = f"{user_id}_{movie_id}_favorite"
            existing = self.activities_table.get(row_key)
            if not existing:
                return True

            self.activities_table.delete(row_key)
            logger.info(f"Removed from vault: {user_id} - {movie_id}")
            return True
        except Exception as e:
            logger.error(f"Error removing from vault: {str(e)}")
            return False

    def get_user_activities(self, user_id: str, activity_type: Optional[str] = None, limit: int = 100) -> List[ActivityResponse]:
        try:
            activities = []
            row_prefix = f"{user_id}_"

            for row in self.activities_table.scan(row_prefix=row_prefix):
                if activity_type and row.get('activity:activity_type') != activity_type:
                    continue

                activity = ActivityResponse(
                    activity_id=row.get('activity:activity_id'),
                    user_id=row.get('activity:user_id'),
                    movie_id=int(row.get('activity:movie_id', 0)),
                    activity_type=row.get('activity:activity_type'),
                    timestamp=row.get('activity:timestamp'),
                    rating=row.get('activity:rating'),
                    review=row.get('activity:review'),
                )
                activities.append(activity)
                if len(activities) >= limit:
                    break

            return activities
        except Exception as e:
            logger.error(f"Error getting activities: {str(e)}")
            return []

    def get_user_vault(self, user_id: str, movie_service, tmdb_service) -> List[dict]:
        from models.schemas import VaultMovieResponse

        activities = self.get_user_activities(user_id, "favorite", limit=200)
        seen = set()
        vault = []

        for activity in sorted(activities, key=lambda a: a.timestamp, reverse=True):
            if activity.movie_id in seen:
                continue
            seen.add(activity.movie_id)

            movie = self._get_movie_metadata(activity.movie_id, movie_service, tmdb_service)

            if not movie:
                vault.append(VaultMovieResponse(
                    id=activity.movie_id,
                    title=f"Movie {activity.movie_id}",
                    saved_at=activity.timestamp,
                ))
                continue

            vault.append(VaultMovieResponse(
                id=movie.id,
                title=movie.title,
                overview=movie.overview or "",
                poster_path=movie.poster_path,
                release_date=movie.release_date,
                vote_average=movie.vote_average,
                genres=movie.genres,
                runtime=movie.runtime,
                saved_at=activity.timestamp,
            ))

        return vault

    def get_user_profile_movies(
        self, user_id: str, activity_type: str, movie_service, tmdb_service, limit: int = 50
    ) -> List[dict]:
        from models.schemas import ProfileMovieResponse

        activities = self.get_user_activities(user_id, activity_type, limit=limit)
        seen = set()
        movies = []

        for activity in sorted(activities, key=lambda a: a.timestamp, reverse=True):
            if activity.movie_id in seen:
                continue
            seen.add(activity.movie_id)

            movie = self._get_movie_metadata(activity.movie_id, movie_service, tmdb_service)

            if not movie:
                movies.append(ProfileMovieResponse(
                    id=activity.movie_id,
                    title=f"Movie {activity.movie_id}",
                    added_at=activity.timestamp,
                ))
                continue

            movies.append(ProfileMovieResponse(
                id=movie.id,
                title=movie.title,
                overview=movie.overview or "",
                poster_path=movie.poster_path,
                release_date=movie.release_date,
                vote_average=movie.vote_average,
                genres=movie.genres,
                runtime=movie.runtime,
                added_at=activity.timestamp,
            ))

        return movies
