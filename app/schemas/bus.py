# Bus Schemas
from typing import Optional
from pydantic import BaseModel


class BusCreate(BaseModel):
    """Request body for creating a new bus"""
    bus_code: str
    plate_no: Optional[str] = None


class BusUpdate(BaseModel):
    """Request body for updating a bus"""
    bus_code: str
    plate_no: Optional[str] = None
    is_active: bool = True


class BusResponse(BaseModel):
    """Response body for bus data"""
    id: int
    bus_code: str
    plate_no: Optional[str]
    is_active: bool
