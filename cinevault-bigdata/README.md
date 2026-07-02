# CineVault BigData

CineVault BigData is a small movie tracking app built for a NoSQL database project. It uses HBase as the main database, FastAPI as the backend, Streamlit as the frontend, and TMDB as the external movie data source.

The app lets users search movies, save favorites, manage a watchlist, mark movies as watched, add ratings/reviews, and get recommendations based on HBase activity data.

## Features

- User registration and login with JWT authentication
- Movie search, trending movies, and movie details from TMDB
- HBase caching for movie metadata
- Watchlist, watched movies, ratings, reviews, and favorites
- Personalized recommendations from user activity
- Movie-based recommendations using co-occurrence analysis
- Docker Compose setup for local development

## Tech Stack

| Layer | Technology |
| --- | --- |
| Frontend | Streamlit |
| Backend | FastAPI, Uvicorn |
| Database | Apache HBase |
| HBase Client | HappyBase / Thrift |
| External API | TMDB API |
| Deployment | Docker Compose |

## Architecture

```text
Streamlit UI
    |
    | HTTP / JSON
    v
FastAPI Backend
    |
    | HappyBase / Thrift
    v
HBase NoSQL Database

TMDB API -> Backend -> HBase movie cache
```

Main HBase tables:

- `users`: user profiles, password hashes, preferences, and email index rows
- `movies`: cached TMDB movie metadata
- `activities`: watchlist, watched, favorite, rating, and review events
- `recommendations`: reserved for future cached recommendation results

## Setup

### 1. Requirements

- Docker
- Docker Compose
- TMDB API key

Create a free TMDB API key from:

```text
https://www.themoviedb.org/settings/api
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and set:

```env
TMDB_API_KEY=your_tmdb_api_key
SECRET_KEY=change-this-secret
```

### 3. Start the App

```bash
docker compose up -d
```

HBase can take a minute or two to become healthy on first startup.

### 4. Open the Services

| Service | URL |
| --- | --- |
| Frontend | http://localhost:8501 |
| API Docs | http://localhost:8000/docs |
| Health Check | http://localhost:8000/health |
| HBase UI | http://localhost:16010 |

### 5. Stop the App

```bash
docker compose down
```

To remove HBase data volumes:

```bash
docker compose down -v
```

## API Overview

Main endpoints:

```text
POST /api/users/register
POST /api/users/login
GET  /api/users/me

GET  /api/movies/search?query=matrix
GET  /api/movies/trending
GET  /api/movies/{movie_id}

POST /api/activity/watchlist
POST /api/activity/watched
POST /api/activity/rate
POST /api/activity/review
POST /api/activity/favorites
GET  /api/activity/vault

GET  /api/recommendations/me/personalized
GET  /api/recommendations/{movie_id}
GET  /api/recommendations/similar-users/me
```

Use Swagger UI at `http://localhost:8000/docs` for interactive testing.

## Recommendation System

The recommendation engine uses HBase activity rows as signals.

Personalized recommendations use weighted user actions:

- favorite: strong signal
- rating: explicit preference
- review: engagement signal
- watched: consumption signal
- watchlist: intent signal

Movie-based recommendations use co-occurrence: users who interacted with the reference movie are found, their other movies are scored, and already-seen movies are filtered out.

## Project Structure

```text
cinevault-bigdata/
  backend/
    api/endpoints/        FastAPI routes
    hbase/                HBase connection and auth helpers
    models/               Pydantic schemas
    recommender/          Recommendation engine
    services/             Business logic
    main.py               Backend entry point
  frontend/
    app.py                Streamlit app
  docker/
    Dockerfile.backend
    Dockerfile.frontend
  docker-compose.yml
  requirements.txt
  .env.example
```

## Notes

- HBase data is stored in Docker volumes.
- The backend creates required HBase tables on startup.
- TMDB is used for external movie data; HBase stores application-owned data and cached movie metadata.
- The project report is available in `RAPPORT_PROJET_NOSQL.tex`.
