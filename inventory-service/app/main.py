from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from .routes import router
from .database import get_database, get_redis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Inventory Service",
    description="Location management service for Smart Helpdesk",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/locations", tags=["locations"])

@app.on_event("startup")
async def startup_event():
    try:
        db = await get_database()
        redis = await get_redis()
        logger.info("Connected to MongoDB and Redis successfully")
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        raise

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "inventory-service"}

@app.get("/")
async def root():
    return {"message": "Inventory Service is running"}

