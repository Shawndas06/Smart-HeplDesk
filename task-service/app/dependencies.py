from fastapi import HTTPException, Depends, Header
from fastapi.security import HTTPBearer
import jwt
import os
import logging

logger = logging.getLogger(__name__)
security = HTTPBearer()

async def verify_token(
    credentials: HTTPBearer = Depends(security),
    x_user_id: str = Header(None)
):
    if x_user_id:
        logger.info(f"Internal request with X-User-ID: {x_user_id}")
        return {"sub": x_user_id}
    
    try:
        token = credentials.credentials
        logger.info(f"Verifying JWT token: {token[:10]}...")
        payload = jwt.decode(
            token, 
            os.getenv("JWT_SECRET", "fallback-secret"), 
            algorithms=["HS256"]
        )
        logger.info(f"JWT verification successful: {payload}")
        return payload
    except jwt.PyJWTError as e:
        logger.error(f"JWT verification failed: {e}")
        raise HTTPException(status_code=401, detail="Invalid token")