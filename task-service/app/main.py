from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from app.routes import tasks
from app.database import get_database, get_redis
from app.dependencies import verify_token
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Task Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    tasks.router, 
    prefix="/tasks", 
    tags=["tasks"],
    dependencies=[Depends(verify_token)]
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "task-service"}

@app.on_event("startup")
async def startup_event():
    try:
        db = await get_database()
        redis = await get_redis()
        logger.info("Connected to MongoDB and Redis successfully")
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        raise