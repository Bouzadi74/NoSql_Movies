import logging
from typing import List, Dict, Tuple
from collections import defaultdict
from hbase.connection import HBaseTable
from models.schemas import RecommendationResponse

logger = logging.getLogger(__name__)


class RecommendationEngine:
    def __init__(self):
        self.activities_table = HBaseTable('activities')
    
    def recommend_for_movie(self, movie_id: int, user_id: str, limit: int = 10) -> List[RecommendationResponse]:
        try:
            users_with_movie = self._find_users_with_movie(movie_id)
            
            if not users_with_movie:
                logger.info(f"No users found for movie {movie_id}")
                return []
            
            co_occurring = self._find_co_occurring_movies(users_with_movie, movie_id)
            user_movies = self._get_user_movies(user_id)
            co_occurring = {mid: score for mid, score in co_occurring.items() if mid not in user_movies}
            sorted_movies = sorted(co_occurring.items(), key=lambda x: x[1], reverse=True)
            
            recommendations = []
            for movie_id_rec, score in sorted_movies[:limit]:
                rec = RecommendationResponse(
                    movie_id=movie_id_rec,
                    title=f"Movie {movie_id_rec}",
                    score=score,
                    reason=f"Users who watched '{movie_id}' also watched this movie"
                )
                recommendations.append(rec)
            
            logger.info(f"Generated {len(recommendations)} recommendations for movie {movie_id}")
            return recommendations
        except Exception as e:
            logger.error(f"Recommendation error: {str(e)}")
            return []

    def recommend_for_user(self, user_id: str, limit: int = 12) -> List[RecommendationResponse]:
        try:
            user_scores = self._get_user_movie_scores(user_id)
            if not user_scores:
                return []

            seen_movies = set(user_scores.keys())
            similar_users = self.get_similar_users(user_id, limit=25)
            candidate_scores = defaultdict(float)

            for other_user, similarity in similar_users:
                for movie_id, score in self._get_user_movie_scores(other_user).items():
                    if movie_id not in seen_movies:
                        candidate_scores[movie_id] += score * max(similarity, 1.0)

            if not candidate_scores:
                for seed_movie, seed_score in sorted(user_scores.items(), key=lambda x: x[1], reverse=True):
                    for other_user in self._find_users_with_movie(seed_movie):
                        if other_user == user_id:
                            continue
                        for movie_id, score in self._get_user_movie_scores(other_user).items():
                            if movie_id not in seen_movies:
                                candidate_scores[movie_id] += score + (seed_score * 0.25)

            recommendations = []
            for movie_id, score in sorted(candidate_scores.items(), key=lambda x: x[1], reverse=True)[:limit]:
                recommendations.append(RecommendationResponse(
                    movie_id=movie_id,
                    title=f"Movie {movie_id}",
                    score=round(float(score), 3),
                    reason="Recommended from people with similar watched and liked movies",
                ))

            return recommendations
        except Exception as e:
            logger.error(f"Personal recommendation error: {str(e)}")
            return []

    def _get_user_movie_scores(self, user_id: str) -> Dict[int, float]:
        scores = defaultdict(float)
        row_prefix = f"{user_id}_"

        for row in self.activities_table.scan(row_prefix=row_prefix, limit=1000):
            movie_id = row.get('activity:movie_id')
            if not movie_id:
                continue

            activity_type = row.get('activity:activity_type')
            movie_id_int = int(movie_id)

            if activity_type == 'favorite':
                scores[movie_id_int] += 4.0
            elif activity_type == 'rated':
                rating = row.get('activity:rating')
                scores[movie_id_int] += float(rating or 3) / 5.0 * 3.0
            elif activity_type == 'reviewed':
                scores[movie_id_int] += 2.5
            elif activity_type == 'watched':
                scores[movie_id_int] += 2.0
            elif activity_type == 'watchlist':
                scores[movie_id_int] += 1.0

        return dict(scores)
    
    def _find_users_with_movie(self, movie_id: int) -> List[str]:
        try:
            users = set()
            movie_id_str = str(movie_id)
            
            for row in self.activities_table.scan(limit=1000):
                if 'activity:movie_id' in row and str(row.get('activity:movie_id')) == movie_id_str:
                    activity_type = row.get('activity:activity_type')
                    if activity_type in ['watched', 'rated', 'reviewed', 'favorite']:
                        user_id = row.get('activity:user_id')
                        if user_id:
                            users.add(user_id)
            
            return list(users)
        except Exception as e:
            logger.error(f"Error finding users: {str(e)}")
            return []
    
    def _find_co_occurring_movies(self, user_ids: List[str], exclude_movie_id: int) -> Dict[int, float]:
        try:
            movie_counts = defaultdict(float)
            exclude_str = str(exclude_movie_id)
            
            for user_id in user_ids:
                row_prefix = f"{user_id}_"
                
                for row in self.activities_table.scan(row_prefix=row_prefix):
                    activity_type = row.get('activity:activity_type')
                    movie_id_str = str(row.get('activity:movie_id', ''))
                    
                    if movie_id_str == exclude_str or not movie_id_str:
                        continue
                    
                    if activity_type == 'watched':
                        movie_counts[int(movie_id_str)] += 2.0
                    elif activity_type == 'rated':
                        rating = row.get('activity:rating')
                        if rating:
                            rating_score = float(rating) / 5.0
                            movie_counts[int(movie_id_str)] += rating_score
                    elif activity_type == 'reviewed':
                        movie_counts[int(movie_id_str)] += 1.5
                    elif activity_type == 'favorite':
                        movie_counts[int(movie_id_str)] += 2.5
            
            return movie_counts
        except Exception as e:
            logger.error(f"Error finding co-occurring movies: {str(e)}")
            return {}
    
    def _get_user_movies(self, user_id: str) -> set:
        try:
            movies = set()
            row_prefix = f"{user_id}_"
            
            for row in self.activities_table.scan(row_prefix=row_prefix, limit=500):
                activity_type = row.get('activity:activity_type')
                if activity_type in ['watched', 'rated', 'reviewed', 'favorite']:
                    movie_id = row.get('activity:movie_id')
                    if movie_id:
                        movies.add(int(movie_id))
            
            return movies
        except Exception as e:
            logger.error(f"Error getting user movies: {str(e)}")
            return set()
    
    def get_similar_users(self, user_id: str, limit: int = 10) -> List[Tuple[str, float]]:
        try:
            ref_movies = self._get_user_movies(user_id)
            if not ref_movies:
                return []
            
            similarity_scores = defaultdict(float)
            
            for row in self.activities_table.scan(limit=5000):
                other_user = row.get('activity:user_id')
                if other_user == user_id or not other_user:
                    continue
                
                activity_type = row.get('activity:activity_type')
                if activity_type not in ['watched', 'rated']:
                    continue
                
                movie_id = row.get('activity:movie_id')
                if movie_id and int(movie_id) in ref_movies:
                    similarity_scores[other_user] += 1.0
            
            sorted_users = sorted(similarity_scores.items(), key=lambda x: x[1], reverse=True)
            return sorted_users[:limit]
        except Exception as e:
            logger.error(f"Error finding similar users: {str(e)}")
            return []
