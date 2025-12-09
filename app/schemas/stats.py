# Stats Schemas
from typing import Optional
from pydantic import BaseModel


class BusTripStats(BaseModel):
    """Statistics for a single bus trip"""
    bus_trip_id: int
    bus_id: str
    date: str
    trip_name: str
    arrival_start_time: str
    arrival_end_time: str
    arrival_count: int


class ScanRecordResponse(BaseModel):
    """Single scan record response"""
    id: int
    bus_trip_id: int
    bus_id: str
    trip_name: str
    scan_time: str
    status: str
    scan_type: str
    gps_lat: float
    gps_lng: float
    gps_accuracy: Optional[float]
    device_token: Optional[str]
