# Checkin Schemas
from typing import Optional
from pydantic import BaseModel, Field


class CheckinRequest(BaseModel):
    """Request body for the check-in endpoint"""
    bus_id: str = Field(..., description="Bus code from QR code (e.g., BUS_01)")
    gps_lat: float = Field(..., ge=-90, le=90, description="GPS latitude")
    gps_lng: float = Field(..., ge=-180, le=180, description="GPS longitude")
    accuracy: Optional[float] = Field(None, description="GPS accuracy in meters")
    device_token: Optional[str] = Field(None, description="Anonymous device identifier")
    scan_type: str = Field("arrival", description="Type of scan (arrival)")


class CheckinResponse(BaseModel):
    """Response body for the check-in endpoint"""
    status: str
    message: str
    bus_trip_id: Optional[int] = None
    arrival_count: Optional[int] = None
