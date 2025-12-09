# Health Check Router
from fastapi import APIRouter

from app.config import FACTORY_LAT, FACTORY_LNG, FACTORY_RADIUS_METERS, TIMEZONE
from app.utils.time import get_current_time

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    """Health check endpoint for monitoring"""
    return {"status": "ok", "timestamp": get_current_time().isoformat()}


@router.get("/api/admin/config")
def get_config():
    """Get current server configuration (for admin dashboard)"""
    return {
        "factory_lat": FACTORY_LAT,
        "factory_lng": FACTORY_LNG,
        "factory_radius_meters": FACTORY_RADIUS_METERS,
        "timezone": str(TIMEZONE),
        "current_time": get_current_time().isoformat()
    }
