from fastapi import Header, HTTPException
from jose import JWTError, jwt
import os

async def verify_token(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")
    
    token = authorization[7:]
    try:
        internal_token = os.getenv("INTERNAL_TOKEN")
        if token == internal_token:
            return {"sub": "internal", "is_internal": True}
        
        payload = jwt.decode(token, os.getenv("JWT_SECRET"), algorithms=["HS256"])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def verify_internal_token(authorization: str = Header(None)):
    if authorization != f"Bearer {os.getenv('INTERNAL_TOKEN')}":
        raise HTTPException(status_code=401, detail="Invalid internal token")
    return "internal"