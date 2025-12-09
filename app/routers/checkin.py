# Check-in Router
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.schemas.checkin import CheckinRequest, CheckinResponse
from app.models import Bus, BusTrip, ScanRecord
from app.config import FACTORY_LAT, FACTORY_LNG, FACTORY_RADIUS_METERS, logger
from app.utils.geo import haversine_distance
from app.utils.time import get_current_time

router = APIRouter(tags=["Check-in"])


@router.post("/checkin", response_model=CheckinResponse)
def checkin(request: CheckinRequest, db: Session = Depends(get_db)):
    """
    Employee check-in endpoint.
    
    This endpoint is called when an employee scans the QR code inside the bus.
    It performs the following validations:
    1. Verify the bus exists and is active
    2. Find an active trip for the current time window
    3. Check if the scan is within the factory geofence
    4. Prevent duplicate check-ins from the same device
    
    Returns appropriate status: success, duplicate, out_of_factory, or invalid_time
    """
    now = get_current_time()
    current_date = now.date()
    current_time = now.time()
    
    # Step 1: Look up the bus
    bus = db.query(Bus).filter(
        Bus.bus_code == request.bus_id,
        Bus.is_active == True
    ).first()
    
    if not bus:
        logger.info(f"Check-in failed: Bus {request.bus_id} not found")
        return CheckinResponse(
            status="error",
            message=f"Bus {request.bus_id} not found or inactive."
        )
    
    # Step 2: Find active trip for current time
    trip = db.query(BusTrip).filter(
        BusTrip.bus_id == bus.id,
        BusTrip.date == current_date,
        BusTrip.arrival_start_time <= current_time,
        BusTrip.arrival_end_time >= current_time,
        BusTrip.is_active == True
    ).first()
    
    if not trip:
        logger.info(f"Check-in failed: No active trip for {request.bus_id} at {current_time}")
        return CheckinResponse(
            status="invalid_time",
            message="No active arrival trip for this bus at this time."
        )
    
    # Step 3: Check geofence
    distance = haversine_distance(
        request.gps_lat, request.gps_lng,
        FACTORY_LAT, FACTORY_LNG
    )
    
    if distance > FACTORY_RADIUS_METERS:
        # Record the out-of-factory scan attempt
        scan_record = ScanRecord(
            bus_trip_id=trip.id,
            scan_time=now,
            gps_lat=request.gps_lat,
            gps_lng=request.gps_lng,
            gps_accuracy=request.accuracy,
            device_token=request.device_token,
            status="out_of_factory",
            scan_type=request.scan_type
        )
        db.add(scan_record)
        db.commit()
        
        logger.info(f"Check-in out_of_factory: {request.bus_id}, distance={distance:.0f}m")
        return CheckinResponse(
            status="out_of_factory",
            message=f"You are {distance:.0f}m away from the factory. Please scan inside the factory area."
        )
    
    # Step 4: Check for duplicate (if device_token provided)
    if request.device_token:
        existing = db.query(ScanRecord).filter(
            ScanRecord.bus_trip_id == trip.id,
            ScanRecord.device_token == request.device_token,
            ScanRecord.status == "success"
        ).first()
        
        if existing:
            logger.info(f"Check-in duplicate: {request.bus_id}, device={request.device_token[:8]}...")
            return CheckinResponse(
                status="duplicate",
                message="This device has already been counted for this trip."
            )
    
    # Step 5: Record successful check-in
    scan_record = ScanRecord(
        bus_trip_id=trip.id,
        scan_time=now,
        gps_lat=request.gps_lat,
        gps_lng=request.gps_lng,
        gps_accuracy=request.accuracy,
        device_token=request.device_token,
        status="success",
        scan_type=request.scan_type
    )
    db.add(scan_record)
    db.commit()
    
    # Get current arrival count
    arrival_count = db.query(ScanRecord).filter(
        ScanRecord.bus_trip_id == trip.id,
        ScanRecord.status == "success",
        ScanRecord.scan_type == "arrival"
    ).count()
    
    logger.info(f"Check-in success: {request.bus_id}, trip={trip.trip_name}, count={arrival_count}")
    return CheckinResponse(
        status="success",
        message="Arrival recorded successfully!",
        bus_trip_id=trip.id,
        arrival_count=arrival_count
    )
