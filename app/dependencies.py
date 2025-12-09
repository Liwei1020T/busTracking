# ============================================
# Dependencies Module
# ============================================
# FastAPI dependencies for database sessions and authentication

from typing import Optional
from fastapi import Header, HTTPException

from app.database import SessionLocal
from app.config import API_SECRET_KEY, logger


def get_db():
    """
    Database dependency for FastAPI.
    Yields a database session and ensures proper cleanup.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def verify_api_key(x_api_key: Optional[str] = Header(None)):
    """
    API key verification dependency.
    If API_SECRET_KEY is set, requires valid API key in header.
    """
    if API_SECRET_KEY:
        if not x_api_key or x_api_key != API_SECRET_KEY:
            logger.warning("Invalid API key attempt")
            raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return True
