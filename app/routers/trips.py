# Trips Router
from typing import List, Optional
from datetime import datetime, time, timedelta
import random
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.dependencies import get_db, verify_api_key
from app.schemas.trip import BusTripCreate, BusTripUpdate, BusTripResponse
from app.models import Bus, BusTrip, ScanRecord
from app.config import FACTORY_LAT, FACTORY_LNG, logger
from app.utils.time import get_current_time

router = APIRouter(prefix="/bus-trips", tags=["Trips"])


@router.get("", response_model=List[BusTripResponse])
def get_trips(
    date: Optional[str] = Query(None, description="Filter by date (YYYY-MM-DD)"),
    bus_id: Optional[int] = Query(None, description="Filter by bus ID"),
    include_inactive: bool = Query(False, description="Include inactive trips"),
    db: Session = Depends(get_db)
):
    """Get all bus trips with optional filters"""
    query = db.query(BusTrip).join(Bus)
    
    if date:
        try:
            filter_date = datetime.strptime(date, "%Y-%m-%d").date()
            query = query.filter(BusTrip.date == filter_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
    
    if bus_id:
        query = query.filter(BusTrip.bus_id == bus_id)
    
    if not include_inactive:
        query = query.filter(BusTrip.is_active == True)
    
    trips = query.order_by(BusTrip.date.desc(), BusTrip.arrival_start_time).all()
    
    return [
        BusTripResponse(
            id=trip.id,
            bus_id=trip.bus_id,
            bus_code=trip.bus.bus_code,
            date=trip.date.isoformat(),
            trip_name=trip.trip_name,
            arrival_start_time=trip.arrival_start_time.strftime("%H:%M"),
            arrival_end_time=trip.arrival_end_time.strftime("%H:%M"),
            is_active=trip.is_active
        )
        for trip in trips
    ]


@router.post("", response_model=BusTripResponse, dependencies=[Depends(verify_api_key)])
def create_trip(trip: BusTripCreate, db: Session = Depends(get_db)):
    """Create a new bus trip (requires API key if configured)"""
    # Validate bus exists
    bus = db.query(Bus).filter(Bus.id == trip.bus_id).first()
    if not bus:
        raise HTTPException(status_code=404, detail="Bus not found")
    
    # Parse date and times
    try:
        trip_date = datetime.strptime(trip.date, "%Y-%m-%d").date()
        start_time = datetime.strptime(trip.arrival_start_time, "%H:%M").time()
        end_time = datetime.strptime(trip.arrival_end_time, "%H:%M").time()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date or time format")
    
    # Check for duplicate
    existing = db.query(BusTrip).filter(
        BusTrip.bus_id == trip.bus_id,
        BusTrip.date == trip_date,
        BusTrip.trip_name == trip.trip_name
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Trip already exists for this bus, date, and name")
    
    new_trip = BusTrip(
        bus_id=trip.bus_id,
        date=trip_date,
        trip_name=trip.trip_name,
        arrival_start_time=start_time,
        arrival_end_time=end_time,
        is_active=True
    )
    db.add(new_trip)
    db.commit()
    db.refresh(new_trip)
    
    logger.info(f"Trip created: {bus.bus_code} - {trip.trip_name} on {trip_date}")
    return BusTripResponse(
        id=new_trip.id,
        bus_id=new_trip.bus_id,
        bus_code=bus.bus_code,
        date=new_trip.date.isoformat(),
        trip_name=new_trip.trip_name,
        arrival_start_time=new_trip.arrival_start_time.strftime("%H:%M"),
        arrival_end_time=new_trip.arrival_end_time.strftime("%H:%M"),
        is_active=new_trip.is_active
    )


@router.put("/{trip_id}", response_model=BusTripResponse, dependencies=[Depends(verify_api_key)])
def update_trip(trip_id: int, trip: BusTripUpdate, db: Session = Depends(get_db)):
    """Update an existing trip (requires API key if configured)"""
    existing = db.query(BusTrip).filter(BusTrip.id == trip_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Trip not found")
    
    # Parse times
    try:
        start_time = datetime.strptime(trip.arrival_start_time, "%H:%M").time()
        end_time = datetime.strptime(trip.arrival_end_time, "%H:%M").time()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid time format")
    
    existing.trip_name = trip.trip_name
    existing.arrival_start_time = start_time
    existing.arrival_end_time = end_time
    existing.is_active = trip.is_active
    db.commit()
    db.refresh(existing)
    
    logger.info(f"Trip updated: ID {trip_id}")
    return BusTripResponse(
        id=existing.id,
        bus_id=existing.bus_id,
        bus_code=existing.bus.bus_code,
        date=existing.date.isoformat(),
        trip_name=existing.trip_name,
        arrival_start_time=existing.arrival_start_time.strftime("%H:%M"),
        arrival_end_time=existing.arrival_end_time.strftime("%H:%M"),
        is_active=existing.is_active
    )


@router.delete("/{trip_id}", dependencies=[Depends(verify_api_key)])
def delete_trip(trip_id: int, db: Session = Depends(get_db)):
    """Delete a trip (requires API key if configured)"""
    existing = db.query(BusTrip).filter(BusTrip.id == trip_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Trip not found")
    
    db.delete(existing)
    db.commit()
    
    logger.info(f"Trip deleted: ID {trip_id}")
    return {"status": "ok", "message": f"Trip {trip_id} deleted"}


@router.post("/admin/init-demo-data", dependencies=[Depends(verify_api_key)])
def init_demo_data(db: Session = Depends(get_db)):
    """Generate sample buses, trips, and scan records for testing"""
    now = get_current_time()
    today = now.date()
    
    bus_codes = ["BUS_01", "BUS_02", "BUS_03", "BUS_04", "BUS_05"]
    buses_created = 0
    
    for i, code in enumerate(bus_codes):
        existing = db.query(Bus).filter(Bus.bus_code == code).first()
        if not existing:
            bus = Bus(
                bus_code=code,
                plate_no=f"WXY {i+1:02d}",
                is_active=True
            )
            db.add(bus)
            buses_created += 1
    
    db.commit()
    
    buses = db.query(Bus).filter(Bus.is_active == True).all()
    if not buses:
        return {"status": "error", "message": "No buses available. Please create buses first."}
    
    shifts = [
        ("Morning Shift", time(6, 0), time(9, 0)),
        ("Night Shift", time(18, 0), time(21, 0))
    ]
    
    trips_created = 0
    scan_records_created = 0
    
    for day_offset in range(30):
        target_date = today - timedelta(days=day_offset)
        
        for bus in buses:
            for shift_name, start_time, end_time in shifts:
                existing_trip = db.query(BusTrip).filter(
                    BusTrip.bus_id == bus.id,
                    BusTrip.date == target_date,
                    BusTrip.trip_name == shift_name
                ).first()
                
                trip = existing_trip
                if not existing_trip:
                    trip = BusTrip(
                        bus_id=bus.id,
                        date=target_date,
                        trip_name=shift_name,
                        arrival_start_time=start_time,
                        arrival_end_time=end_time,
                        is_active=True
                    )
                    db.add(trip)
                    db.commit()
                    db.refresh(trip)
                    trips_created += 1
                
                # Add scan records for past dates
                if day_offset > 0 and not existing_trip:
                    num_successful = random.randint(15, 45)
                    num_duplicate = random.randint(0, 5)
                    num_out_of_factory = random.randint(0, 3)
                    
                    scan_date = datetime.combine(target_date, start_time)
                    
                    for j in range(num_successful):
                        scan_record = ScanRecord(
                            bus_trip_id=trip.id,
                            scan_time=scan_date + timedelta(minutes=random.randint(0, 180)),
                            gps_lat=FACTORY_LAT + random.uniform(-0.0005, 0.0005),
                            gps_lng=FACTORY_LNG + random.uniform(-0.0005, 0.0005),
                            gps_accuracy=random.uniform(5, 50),
                            device_token=f"demo-device-{j:04d}-{random.randint(1000, 9999)}",
                            status="success",
                            scan_type="arrival"
                        )
                        db.add(scan_record)
                        scan_records_created += 1
                    
                    for j in range(num_duplicate):
                        scan_record = ScanRecord(
                            bus_trip_id=trip.id,
                            scan_time=scan_date + timedelta(minutes=random.randint(0, 180)),
                            gps_lat=FACTORY_LAT + random.uniform(-0.0005, 0.0005),
                            gps_lng=FACTORY_LNG + random.uniform(-0.0005, 0.0005),
                            gps_accuracy=random.uniform(5, 50),
                            device_token=f"demo-dup-{j:04d}",
                            status="duplicate",
                            scan_type="arrival"
                        )
                        db.add(scan_record)
                        scan_records_created += 1
                    
                    for j in range(num_out_of_factory):
                        scan_record = ScanRecord(
                            bus_trip_id=trip.id,
                            scan_time=scan_date + timedelta(minutes=random.randint(0, 180)),
                            gps_lat=FACTORY_LAT + random.uniform(0.01, 0.02),
                            gps_lng=FACTORY_LNG + random.uniform(0.01, 0.02),
                            gps_accuracy=random.uniform(10, 100),
                            device_token=f"demo-outside-{j:04d}",
                            status="out_of_factory",
                            scan_type="arrival"
                        )
                        db.add(scan_record)
                        scan_records_created += 1
    
    db.commit()
    
    return {
        "status": "ok",
        "message": "Demo data generated successfully",
        "buses_created": buses_created,
        "trips_created": trips_created,
        "scan_records_created": scan_records_created
    }
