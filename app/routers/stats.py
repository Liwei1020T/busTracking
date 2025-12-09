# Stats Router
from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.dependencies import get_db
from app.schemas.stats import BusTripStats, ScanRecordResponse
from app.models import Bus, BusTrip, ScanRecord
from app.utils.time import get_current_time

router = APIRouter(tags=["Statistics"])


@router.get("/stats", response_model=List[BusTripStats])
def get_stats(
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
    db: Session = Depends(get_db)
):
    """
    Get trip summary statistics for a specific date.
    
    Returns arrival counts for all trips on the specified date.
    If no date is provided, defaults to today.
    """
    # Parse date or use today
    if date:
        try:
            query_date = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
    else:
        query_date = get_current_time().date()
    
    # Query trips with arrival counts
    trips = db.query(BusTrip).join(Bus).filter(
        BusTrip.date == query_date,
        BusTrip.is_active == True,
        Bus.is_active == True
    ).all()
    
    results = []
    for trip in trips:
        # Count successful arrivals
        arrival_count = db.query(ScanRecord).filter(
            ScanRecord.bus_trip_id == trip.id,
            ScanRecord.status == "success",
            ScanRecord.scan_type == "arrival"
        ).count()
        
        results.append(BusTripStats(
            bus_trip_id=trip.id,
            bus_id=trip.bus.bus_code,
            date=trip.date.isoformat(),
            trip_name=trip.trip_name,
            arrival_start_time=trip.arrival_start_time.strftime("%H:%M"),
            arrival_end_time=trip.arrival_end_time.strftime("%H:%M"),
            arrival_count=arrival_count
        ))
    
    return results


@router.get("/scan-records")
def get_scan_records(
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
    bus_id: Optional[str] = Query(None, description="Filter by bus code"),
    bus_trip_id: Optional[int] = Query(None, description="Filter by trip ID"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    offset: int = Query(0, ge=0, description="Number of records to skip"),
    db: Session = Depends(get_db)
):
    """
    Get raw scan records for a specific date with pagination.
    
    Can be filtered by bus_id or bus_trip_id.
    Returns all scan records including failed attempts.
    Supports pagination via limit and offset parameters.
    """
    # Parse date or use today
    if date:
        try:
            query_date = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
    else:
        query_date = get_current_time().date()
    
    # Build query with eager loading to avoid N+1
    query = db.query(ScanRecord).options(
        joinedload(ScanRecord.bus_trip).joinedload(BusTrip.bus)
    ).join(BusTrip).join(Bus).filter(
        BusTrip.date == query_date
    )
    
    if bus_id:
        query = query.filter(Bus.bus_code == bus_id)
    
    if bus_trip_id:
        query = query.filter(ScanRecord.bus_trip_id == bus_trip_id)
    
    # Get total count before pagination
    total = query.count()
    
    # Apply pagination and ordering
    records = query.order_by(ScanRecord.scan_time.desc()).offset(offset).limit(limit).all()
    
    results = []
    for record in records:
        # Mask device token for privacy (show only first 8 chars)
        masked_token = None
        if record.device_token:
            masked_token = record.device_token[:8] + "..." if len(record.device_token) > 8 else record.device_token
        
        results.append(ScanRecordResponse(
            id=record.id,
            bus_trip_id=record.bus_trip_id,
            bus_id=record.bus_trip.bus.bus_code,
            trip_name=record.bus_trip.trip_name,
            scan_time=record.scan_time.isoformat(),
            status=record.status,
            scan_type=record.scan_type,
            gps_lat=record.gps_lat,
            gps_lng=record.gps_lng,
            gps_accuracy=record.gps_accuracy,
            device_token=masked_token
        ))
    
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "records": results
    }
