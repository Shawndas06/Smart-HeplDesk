from fastapi import Depends, HTTPException, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
import os
import logging

logger = logging.getLogger(__name__)
security = HTTPBearer()

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    
    try:
        internal_token = os.getenv("INTERNAL_TOKEN")
        if token == internal_token:
            return {"sub": "internal", "role": "system"}

        jwt_secret = os.getenv("JWT_SECRET")
        payload = jwt.decode(token, jwt_secret, algorithms=["HS256"])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return payload
        
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def verify_internal_token(x_user_id: str = Header(None), authorization: str = Header(None)):
    if x_user_id:
        return {"sub": x_user_id, "role": "internal"}
    # Fallback: принимать INTERNAL_TOKEN в Authorization, даже если X-User-ID отсутствует
    internal_token = os.getenv("INTERNAL_TOKEN")
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
        if token == internal_token:
            return {"sub": "internal", "role": "system"}
    raise HTTPException(status_code=401, detail="Missing X-User-ID header")

