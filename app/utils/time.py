# Time utilities
from datetime import datetime
from app.config import TIMEZONE


def get_current_time() -> datetime:
    """Get current datetime in the configured timezone"""
    return datetime.now(TIMEZONE)
