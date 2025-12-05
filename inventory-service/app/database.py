import motor.motor_asyncio
import redis.asyncio as redis
import os

mongodb_url = os.getenv("MONGODB_URL", "mongodb://admin:admin@localhost:27017/smart_helpdesk?authSource=admin")
client = motor.motor_asyncio.AsyncIOMotorClient(mongodb_url)
db = client.smart_helpdesk

redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
redis_client = redis.from_url(redis_url, decode_responses=True)

locations_collection = db.locations

async def get_database():
    return db

async def get_redis():
    return redis_client

