# ============================================
# Bus Arrival Headcount Tracking System
# FastAPI Backend
# ============================================
#
# This is the main backend application for the bus arrival
# headcount tracking system. It provides API endpoints for:
# - Employee check-in via QR code scanning
# - Admin dashboard data retrieval
# - CSV export for Excel
# - Bus and trip management
#
# ============================================

import os
import math
import csv
import json
import io
import re
import base64
from datetime import datetime, date, time, timedelta
from typing import Optional, List
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, Date, Time, DateTime, ForeignKey, func
from sqlalchemy.orm import sessionmaker, relationship, declarative_base
from dotenv import load_dotenv

# ============================================
# Configuration
# ============================================

# Load environment variables from .env file
load_dotenv()

# Factory geofence configuration
# These coordinates define the center of the factory area
# Only scans within FACTORY_RADIUS_METERS will be accepted
FACTORY_LAT = float(os.getenv("FACTORY_LAT", "3.1234"))
FACTORY_LNG = float(os.getenv("FACTORY_LNG", "101.5678"))
FACTORY_RADIUS_METERS = float(os.getenv("FACTORY_RADIUS_METERS", "100"))

# Timezone configuration
# All date/time operations use this timezone
TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "Asia/Kuala_Lumpur"))

# Local folder to store generated files (CSV exports, QR images, etc.)
GENERATED_DIR = os.getenv("GENERATED_DIR", "generated_files")
os.makedirs(GENERATED_DIR, exist_ok=True)
QR_STATE_FILE = os.path.join(GENERATED_DIR, "qr_state.json")

# Database configuration
# Supports both SQLite (local) and PostgreSQL (production)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./bus_headcount.db")

# Handle PostgreSQL URL format from Render/Supabase
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# ============================================
# Database Setup (SQLAlchemy)
# ============================================

# Create database engine with appropriate settings
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ============================================
# Database Models
# ============================================

class Bus(Base):
    """
    Represents a bus in the system.
    Each bus has a unique bus_code that is encoded in QR codes.
    """
    __tablename__ = "buses"

    id = Column(Integer, primary_key=True, index=True)
    bus_code = Column(String(50), unique=True, nullable=False, index=True)  # e.g., "BUS_01"
    plate_no = Column(String(50), nullable=True)  # License plate number
    is_active = Column(Boolean, default=True)

    # Relationship to trips
    trips = relationship("BusTrip", back_populates="bus", cascade="all, delete-orphan")


class BusTrip(Base):
    """
    Represents a specific bus trip on a specific date.
    Each bus can have multiple trips per day (e.g., Morning Shift, Night Shift).
    """
    __tablename__ = "bus_trips"

    id = Column(Integer, primary_key=True, index=True)
    bus_id = Column(Integer, ForeignKey("buses.id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, nullable=False)
    trip_name = Column(String(100), nullable=False)  # e.g., "Morning Shift"
    arrival_start_time = Column(Time, nullable=False)  # Start of arrival window
    arrival_end_time = Column(Time, nullable=False)  # End of arrival window
    is_active = Column(Boolean, default=True)

    # Relationships
    bus = relationship("Bus", back_populates="trips")
    scan_records = relationship("ScanRecord", back_populates="bus_trip", cascade="all, delete-orphan")


class ScanRecord(Base):
    """
    Records each scan attempt from an employee's device.
    Uses device_token for anonymous de-duplication.
    """
    __tablename__ = "scan_records"

    id = Column(Integer, primary_key=True, index=True)
    bus_trip_id = Column(Integer, ForeignKey("bus_trips.id", ondelete="CASCADE"), nullable=False)
    scan_time = Column(DateTime, nullable=False)
    gps_lat = Column(Float, nullable=False)
    gps_lng = Column(Float, nullable=False)
    gps_accuracy = Column(Float, nullable=True)
    device_token = Column(String(100), nullable=True, index=True)
    status = Column(String(50), nullable=False)  # success, duplicate, out_of_factory, invalid_time
    scan_type = Column(String(50), default="arrival")

    # Relationship
    bus_trip = relationship("BusTrip", back_populates="scan_records")


# Create all tables
Base.metadata.create_all(bind=engine)


# ============================================
# Pydantic Models (Request/Response Schemas)
# ============================================

class CheckinRequest(BaseModel):
    """Request body for the check-in endpoint"""
    bus_id: str = Field(..., description="Bus code from QR code (e.g., BUS_01)")
    gps_lat: float = Field(..., description="GPS latitude")
    gps_lng: float = Field(..., description="GPS longitude")
    accuracy: Optional[float] = Field(None, description="GPS accuracy in meters")
    device_token: Optional[str] = Field(None, description="Anonymous device identifier")
    scan_type: str = Field("arrival", description="Type of scan (arrival)")


class CheckinResponse(BaseModel):
    """Response body for the check-in endpoint"""
    status: str
    message: str
    bus_trip_id: Optional[int] = None
    arrival_count: Optional[int] = None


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


class QRCodeEntry(BaseModel):
    """Single QR entry stored for generator"""
    bus_id: str
    url: str
    qr_data_url: str
    qr_file_url: Optional[str] = None
    qr_file_path: Optional[str] = None


class QRState(BaseModel):
    """Persisted QR generator state"""
    base_url: Optional[str] = None
    entries: List[QRCodeEntry] = Field(default_factory=list)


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


# ============================================
# Helper Functions
# ============================================

def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate the distance between two GPS coordinates using the Haversine formula.
    
    The Haversine formula determines the great-circle distance between two points
    on a sphere given their longitudes and latitudes.
    
    Args:
        lat1, lng1: First point coordinates (in degrees)
        lat2, lng2: Second point coordinates (in degrees)
    
    Returns:
        Distance in meters
    """
    # Earth's radius in meters
    R = 6371000
    
    # Convert degrees to radians
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)
    
    # Haversine formula
    a = math.sin(delta_phi / 2) ** 2 + \
        math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c


def get_current_time() -> datetime:
    """Get current datetime in the configured timezone"""
    return datetime.now(TIMEZONE)


def get_db():
    """Get a database session"""
    db = SessionLocal()
    try:
        return db
    finally:
        pass  # Caller is responsible for closing


def save_generated_file(filename: str, content: str):
    """
    Save generated content into the shared folder so it can be accessed from the system.
    Files are served under /static/generated_files when using the default directory.
    """
    safe_name = os.path.basename(filename)
    file_path = os.path.join(GENERATED_DIR, safe_name)
    with open(file_path, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    return file_path


def load_qr_state():
    """Load QR generator state from disk"""
    if not os.path.exists(QR_STATE_FILE):
        return {"base_url": None, "entries": []}
    try:
        with open(QR_STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"base_url": None, "entries": []}


def save_qr_state(state: QRState):
    """Persist QR generator state to disk"""
    payload = state.model_dump()

    # Save images to disk and attach file URLs
    for entry in payload.get("entries", []):
        data_url = entry.get("qr_data_url", "")
        bus_id = entry.get("bus_id", "QR")
        if data_url.startswith("data:image"):
            try:
                _, b64data = data_url.split(",", 1)
                binary = base64.b64decode(b64data)
                safe_bus = re.sub(r"[^A-Za-z0-9_-]", "_", bus_id)
                filename = f"qr_{safe_bus}.png"
                file_path = os.path.join(GENERATED_DIR, filename)
                with open(file_path, "wb") as img_file:
                    img_file.write(binary)
                entry["qr_file_path"] = file_path
                entry["qr_file_url"] = f"/static/{GENERATED_DIR}/{filename}"
            except Exception:
                # If decoding fails, skip file creation but keep data URL
                entry["qr_file_path"] = None
                entry["qr_file_url"] = None

    with open(QR_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return QR_STATE_FILE


# ============================================
# FastAPI Application
# ============================================

app = FastAPI(
    title="Bus Arrival Headcount Tracking System",
    description="API for tracking bus arrival headcount using QR codes and GPS",
    version="1.0.0"
)

# Enable CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files (HTML pages)
app.mount("/static", StaticFiles(directory="."), name="static")


# ============================================
# API Endpoints
# ============================================

@app.get("/health")
def health_check():
    """Health check endpoint for monitoring"""
    return {"status": "ok", "timestamp": get_current_time().isoformat()}


@app.get("/api/admin/config")
def get_config():
    """Get current server configuration (for admin dashboard)"""
    return {
        "factory_lat": FACTORY_LAT,
        "factory_lng": FACTORY_LNG,
        "factory_radius_meters": FACTORY_RADIUS_METERS,
        "timezone": str(TIMEZONE),
        "current_time": get_current_time().isoformat()
    }


@app.post("/api/checkin", response_model=CheckinResponse)
def checkin(request: CheckinRequest):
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
    db = SessionLocal()
    try:
        now = get_current_time()
        current_date = now.date()
        current_time = now.time()
        
        # Step 1: Look up the bus
        bus = db.query(Bus).filter(
            Bus.bus_code == request.bus_id,
            Bus.is_active == True
        ).first()
        
        if not bus:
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
        
        return CheckinResponse(
            status="success",
            message="Arrival recorded successfully!",
            bus_trip_id=trip.id,
            arrival_count=arrival_count
        )
        
    finally:
        db.close()


@app.get("/api/stats", response_model=List[BusTripStats])
def get_stats(date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format")):
    """
    Get trip summary statistics for a specific date.
    
    Returns arrival counts for all trips on the specified date.
    If no date is provided, defaults to today.
    """
    db = SessionLocal()
    try:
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
        
    finally:
        db.close()


@app.get("/api/scan-records", response_model=List[ScanRecordResponse])
def get_scan_records(
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
    bus_id: Optional[str] = Query(None, description="Filter by bus code"),
    bus_trip_id: Optional[int] = Query(None, description="Filter by trip ID")
):
    """
    Get raw scan records for a specific date.
    
    Can be filtered by bus_id or bus_trip_id.
    Returns all scan records including failed attempts.
    """
    db = SessionLocal()
    try:
        # Parse date or use today
        if date:
            try:
                query_date = datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        else:
            query_date = get_current_time().date()
        
        # Build query
        query = db.query(ScanRecord).join(BusTrip).join(Bus).filter(
            BusTrip.date == query_date
        )
        
        if bus_id:
            query = query.filter(Bus.bus_code == bus_id)
        
        if bus_trip_id:
            query = query.filter(ScanRecord.bus_trip_id == bus_trip_id)
        
        records = query.order_by(ScanRecord.scan_time.desc()).all()
        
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
        
        return results
        
    finally:
        db.close()


@app.get("/api/export/summary")
def export_summary(date: str = Query(..., description="Date in YYYY-MM-DD format")):
    """
    Export trip summary as CSV file.
    
    Downloads a CSV file with arrival counts per bus trip.
    Compatible with Excel.
    """
    db = SessionLocal()
    try:
        # Parse date
        try:
            query_date = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        
        # Get stats
        trips = db.query(BusTrip).join(Bus).filter(
            BusTrip.date == query_date,
            BusTrip.is_active == True,
            Bus.is_active == True
        ).all()
        
        # Build CSV
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            "Date", "Bus ID", "Trip Name", 
            "Arrival Start", "Arrival End", "Arrival Count"
        ])
        
        # Write data
        for trip in trips:
            arrival_count = db.query(ScanRecord).filter(
                ScanRecord.bus_trip_id == trip.id,
                ScanRecord.status == "success",
                ScanRecord.scan_type == "arrival"
            ).count()
            
            writer.writerow([
                trip.date.isoformat(),
                trip.bus.bus_code,
                trip.trip_name,
                trip.arrival_start_time.strftime("%H:%M"),
                trip.arrival_end_time.strftime("%H:%M"),
                arrival_count
            ])
        
        # Return as downloadable CSV
        csv_content = output.getvalue()
        filename = f"bus_arrival_summary_{date}.csv"
        save_generated_file(filename, csv_content)
        
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    finally:
        db.close()


@app.get("/api/export/raw")
def export_raw(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    bus_id: Optional[str] = Query(None, description="Filter by bus code")
):
    """
    Export raw scan records as CSV file.
    
    Downloads a CSV file with all scan records for the date.
    Compatible with Excel.
    """
    db = SessionLocal()
    try:
        # Parse date
        try:
            query_date = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        
        # Build query
        query = db.query(ScanRecord).join(BusTrip).join(Bus).filter(
            BusTrip.date == query_date
        )
        
        if bus_id:
            query = query.filter(Bus.bus_code == bus_id)
        
        records = query.order_by(ScanRecord.scan_time).all()
        
        # Build CSV
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            "Date", "Bus ID", "Trip Name", "Scan Time",
            "Status", "Scan Type", "GPS Lat", "GPS Lng",
            "GPS Accuracy", "Device Token"
        ])
        
        # Write data
        for record in records:
            writer.writerow([
                record.bus_trip.date.isoformat(),
                record.bus_trip.bus.bus_code,
                record.bus_trip.trip_name,
                record.scan_time.isoformat(),
                record.status,
                record.scan_type,
                record.gps_lat,
                record.gps_lng,
                record.gps_accuracy or "",
                record.device_token[:8] + "..." if record.device_token and len(record.device_token) > 8 else (record.device_token or "")
            ])
        
        # Return as downloadable CSV
        csv_content = output.getvalue()
        filename = f"bus_arrival_raw_{date}.csv"
        save_generated_file(filename, csv_content)
        
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    finally:
        db.close()


# ============================================
# QR Generator State Endpoints
# ============================================

@app.get("/api/admin/qr-state", response_model=QRState)
def get_qr_state():
    """Retrieve persisted QR generator state"""
    state = load_qr_state()
    return QRState(**state)


@app.post("/api/admin/qr-state", response_model=dict)
def set_qr_state(state: QRState):
    """Persist QR generator state to server storage"""
    path = save_qr_state(state)
    return {"status": "ok", "saved_path": path}


# ============================================
# Bus Management Endpoints
# ============================================

@app.get("/api/buses", response_model=List[BusResponse])
def get_buses(include_inactive: bool = Query(False, description="Include inactive buses")):
    """Get all buses"""
    db = SessionLocal()
    try:
        query = db.query(Bus)
        if not include_inactive:
            query = query.filter(Bus.is_active == True)
        
        buses = query.order_by(Bus.bus_code).all()
        
        return [
            BusResponse(
                id=bus.id,
                bus_code=bus.bus_code,
                plate_no=bus.plate_no,
                is_active=bus.is_active
            )
            for bus in buses
        ]
        
    finally:
        db.close()


@app.post("/api/buses", response_model=BusResponse)
def create_bus(bus: BusCreate):
    """Create a new bus"""
    db = SessionLocal()
    try:
        # Check if bus code already exists
        existing = db.query(Bus).filter(Bus.bus_code == bus.bus_code).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Bus code {bus.bus_code} already exists")
        
        new_bus = Bus(
            bus_code=bus.bus_code,
            plate_no=bus.plate_no,
            is_active=True
        )
        db.add(new_bus)
        db.commit()
        db.refresh(new_bus)
        
        return BusResponse(
            id=new_bus.id,
            bus_code=new_bus.bus_code,
            plate_no=new_bus.plate_no,
            is_active=new_bus.is_active
        )
        
    finally:
        db.close()


@app.put("/api/buses/{bus_id}", response_model=BusResponse)
def update_bus(bus_id: int, bus: BusUpdate):
    """Update an existing bus"""
    db = SessionLocal()
    try:
        existing = db.query(Bus).filter(Bus.id == bus_id).first()
        if not existing:
            raise HTTPException(status_code=404, detail="Bus not found")
        
        # Check if new bus code conflicts with another bus
        conflict = db.query(Bus).filter(
            Bus.bus_code == bus.bus_code,
            Bus.id != bus_id
        ).first()
        if conflict:
            raise HTTPException(status_code=400, detail=f"Bus code {bus.bus_code} already exists")
        
        existing.bus_code = bus.bus_code
        existing.plate_no = bus.plate_no
        existing.is_active = bus.is_active
        
        db.commit()
        db.refresh(existing)
        
        return BusResponse(
            id=existing.id,
            bus_code=existing.bus_code,
            plate_no=existing.plate_no,
            is_active=existing.is_active
        )
        
    finally:
        db.close()


@app.delete("/api/buses/{bus_id}")
def delete_bus(bus_id: int):
    """Delete a bus and all related data"""
    db = SessionLocal()
    try:
        existing = db.query(Bus).filter(Bus.id == bus_id).first()
        if not existing:
            raise HTTPException(status_code=404, detail="Bus not found")
        
        db.delete(existing)
        db.commit()
        
        return {"status": "success", "message": f"Bus {existing.bus_code} deleted"}
        
    finally:
        db.close()


# ============================================
# Bus Trip Management Endpoints
# ============================================

@app.get("/api/bus-trips", response_model=List[BusTripResponse])
def get_bus_trips(
    date: Optional[str] = Query(None, description="Filter by date (YYYY-MM-DD)"),
    bus_id: Optional[int] = Query(None, description="Filter by bus ID"),
    include_inactive: bool = Query(False, description="Include inactive trips")
):
    """Get all bus trips with optional filters"""
    db = SessionLocal()
    try:
        query = db.query(BusTrip).join(Bus)
        
        if date:
            try:
                query_date = datetime.strptime(date, "%Y-%m-%d").date()
                query = query.filter(BusTrip.date == query_date)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        
        if bus_id:
            query = query.filter(BusTrip.bus_id == bus_id)
        
        if not include_inactive:
            query = query.filter(BusTrip.is_active == True)
        
        trips = query.order_by(BusTrip.date.desc(), Bus.bus_code, BusTrip.arrival_start_time).all()
        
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
        
    finally:
        db.close()


@app.post("/api/bus-trips", response_model=BusTripResponse)
def create_bus_trip(trip: BusTripCreate):
    """Create a new bus trip"""
    db = SessionLocal()
    try:
        # Check if bus exists
        bus = db.query(Bus).filter(Bus.id == trip.bus_id).first()
        if not bus:
            raise HTTPException(status_code=404, detail="Bus not found")
        
        # Parse date and times
        try:
            trip_date = datetime.strptime(trip.date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        
        try:
            start_time = datetime.strptime(trip.arrival_start_time, "%H:%M").time()
            end_time = datetime.strptime(trip.arrival_end_time, "%H:%M").time()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid time format. Use HH:MM.")
        
        # Check if trip already exists
        existing = db.query(BusTrip).filter(
            BusTrip.bus_id == trip.bus_id,
            BusTrip.date == trip_date,
            BusTrip.trip_name == trip.trip_name
        ).first()
        if existing:
            raise HTTPException(
                status_code=400, 
                detail=f"Trip '{trip.trip_name}' already exists for this bus on {trip.date}"
            )
        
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
        
    finally:
        db.close()


@app.put("/api/bus-trips/{trip_id}", response_model=BusTripResponse)
def update_bus_trip(trip_id: int, trip: BusTripUpdate):
    """Update an existing bus trip"""
    db = SessionLocal()
    try:
        existing = db.query(BusTrip).filter(BusTrip.id == trip_id).first()
        if not existing:
            raise HTTPException(status_code=404, detail="Trip not found")
        
        # Parse times
        try:
            start_time = datetime.strptime(trip.arrival_start_time, "%H:%M").time()
            end_time = datetime.strptime(trip.arrival_end_time, "%H:%M").time()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid time format. Use HH:MM.")
        
        existing.trip_name = trip.trip_name
        existing.arrival_start_time = start_time
        existing.arrival_end_time = end_time
        existing.is_active = trip.is_active
        
        db.commit()
        db.refresh(existing)
        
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
        
    finally:
        db.close()


@app.delete("/api/bus-trips/{trip_id}")
def delete_bus_trip(trip_id: int):
    """Delete a bus trip and all related scan records"""
    db = SessionLocal()
    try:
        existing = db.query(BusTrip).filter(BusTrip.id == trip_id).first()
        if not existing:
            raise HTTPException(status_code=404, detail="Trip not found")
        
        trip_name = existing.trip_name
        bus_code = existing.bus.bus_code
        
        db.delete(existing)
        db.commit()
        
        return {"status": "success", "message": f"Trip '{trip_name}' for {bus_code} deleted"}
        
    finally:
        db.close()


# ============================================
# Admin Endpoints
# ============================================

@app.post("/api/admin/init-demo-data")
def init_demo_data():
    """
    Initialize demo data for testing.
    
    Creates sample buses and trips for today if they don't exist.
    """
    db = SessionLocal()
    try:
        today = get_current_time().date()
        
        # Create demo buses if they don't exist
        bus_codes = ["BUS_01", "BUS_02", "BUS_03", "BUS_04", "BUS_05"]
        
        for i, code in enumerate(bus_codes):
            existing = db.query(Bus).filter(Bus.bus_code == code).first()
            if not existing:
                bus = Bus(
                    bus_code=code,
                    plate_no=f"WXY {i+1:02d}",
                    is_active=True
                )
                db.add(bus)
        
        db.commit()
        
        # Create trips for today
        shifts = [
            ("Morning Shift", time(6, 0), time(9, 0)),
            ("Night Shift", time(18, 0), time(21, 0))
        ]
        
        buses = db.query(Bus).filter(Bus.is_active == True).all()
        
        trips_created = 0
        for bus in buses:
            for shift_name, start_time, end_time in shifts:
                # Check if trip already exists
                existing_trip = db.query(BusTrip).filter(
                    BusTrip.bus_id == bus.id,
                    BusTrip.date == today,
                    BusTrip.trip_name == shift_name
                ).first()
                
                if not existing_trip:
                    trip = BusTrip(
                        bus_id=bus.id,
                        date=today,
                        trip_name=shift_name,
                        arrival_start_time=start_time,
                        arrival_end_time=end_time,
                        is_active=True
                    )
                    db.add(trip)
                    trips_created += 1
        
        db.commit()
        
        return {
            "status": "success",
            "message": f"Demo data initialized. Created {trips_created} new trips for {today}.",
            "date": today.isoformat()
        }
        
    finally:
        db.close()


# ============================================
# Application Startup
# ============================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
