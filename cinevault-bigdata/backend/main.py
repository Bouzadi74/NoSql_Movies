import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

from api.endpoints import health, users, movies, activity, recommendations
from hbase.connection import HBaseConnection, create_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up CineVault API...")
    try:
        hbase_conn = HBaseConnection()
        if hbase_conn.is_connected():
            logger.info("HBase reachable, ensuring required tables exist")
            if not create_tables():
                logger.warning("HBase table creation did not complete; write endpoints may reject requests")
        else:
            logger.warning("HBase not reachable at startup, proceeding without cache")
    except Exception as e:
        logger.error(f"Startup error: {str(e)}")
    
    yield
    
    logger.info("Shutting down CineVault API...")
    try:
        hbase_conn = HBaseConnection()
        hbase_conn.close()
    except Exception as e:
        logger.error(f"Shutdown error: {str(e)}")


app = FastAPI(
    title="CineVault BigData API",
    description="Letterboxd-inspired movie tracking platform with BigData recommendations",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]
)

logger.info("Registering API routers...")
app.include_router(health.router)
app.include_router(users.router)
app.include_router(movies.router)
app.include_router(activity.router)
app.include_router(recommendations.router)

@app.get("/")
async def root():
    return {
        "message": "Welcome to CineVault BigData API",
        "docs": "/docs",
        "version": "1.0.0"
    }


if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=os.getenv("API_ENV") == "development"
    )
