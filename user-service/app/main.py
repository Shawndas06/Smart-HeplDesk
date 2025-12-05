from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from .routes import router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="User Service",
    description="User management service for Smart Helpdesk",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/users", tags=["users"])

@app.on_event("startup")
async def startup_event():
    try:
        logger.info("User Service started - using Keycloak for user management")
    except Exception as e:
        logger.error(f"Startup error: {e}")
        raise

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "user-service"}

@app.get("/")
async def root():
    return {"message": "User Service is running"}

