from fastapi import Header, HTTPException
import os

async def verify_internal_token(authorization: str = Header(None)):
    if authorization != f"Bearer {os.getenv('INTERNAL_TOKEN')}":
        raise HTTPException(status_code=401, detail="Invalid internal token")
    return "internal"