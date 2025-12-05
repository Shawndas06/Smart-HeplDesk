from fastapi import FastAPI
from app.routes import webhook
from app.bot import bot_instance
import asyncio
import logging

app = FastAPI(title="Telegram Bot Service")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app.include_router(webhook.router, prefix="/webhook", tags=["webhook"])

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "telegram-bot"}

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(bot_instance.start_polling())
    logger.info("Telegram bot started")

@app.on_event("shutdown")
async def shutdown_event():
    await bot_instance.app.updater.stop()
    await bot_instance.app.stop()
    await bot_instance.app.shutdown()
    logger.info("Telegram bot stopped")