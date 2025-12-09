# Exports Router
from typing import Optional
from datetime import datetime
import csv
import io
from fastapi import APIRouter, Depends, Query, HTTPException, Response
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models import Bus, BusTrip, ScanRecord
from app.utils.files import save_generated_file

router = APIRouter(prefix="/export", tags=["Exports"])


@router.get("/summary")
def export_summary(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    db: Session = Depends(get_db)
):
    """
    Export trip summary as CSV file.
    
    Downloads a CSV file with arrival counts per bus trip.
    Compatible with Excel.
    """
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


@router.get("/raw")
def export_raw(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    bus_id: Optional[str] = Query(None, description="Filter by bus code"),
    db: Session = Depends(get_db)
):
    """
    Export raw scan records as CSV file.
    
    Downloads a CSV file with all scan records for the date.
    Compatible with Excel.
    """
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
    
    records = query.order_by(ScanRecord.scan_time.desc()).all()
    
    # Build CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        "Date", "Bus ID", "Trip Name", "Scan Time",
        "Status", "Scan Type", "GPS Lat", "GPS Lng",
        "GPS Accuracy", "Device Token (Masked)"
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
