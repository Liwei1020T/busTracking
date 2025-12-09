# Trip Schemas
from pydantic import BaseModel, Field


class BusTripCreate(BaseModel):
    """Request body for creating a new bus trip"""
    bus_id: int
    date: str = Field(..., description="Date in YYYY-MM-DD format")
    trip_name: str
    arrival_start_time: str = Field(..., description="Start time in HH:MM format")
    arrival_end_time: str = Field(..., description="End time in HH:MM format")


class BusTripUpdate(BaseModel):
    """Request body for updating a bus trip"""
    trip_name: str
    arrival_start_time: str = Field(..., description="Start time in HH:MM format")
    arrival_end_time: str = Field(..., description="End time in HH:MM format")
    is_active: bool = True


class BusTripResponse(BaseModel):
    """Response body for bus trip data"""
    id: int
    bus_id: int
    bus_code: str
    date: str
    trip_name: str
    arrival_start_time: str
    arrival_end_time: str
    is_active: bool
