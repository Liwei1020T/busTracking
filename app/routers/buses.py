# Buses Router
from typing import List
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.dependencies import get_db, verify_api_key
from app.schemas.bus import BusCreate, BusUpdate, BusResponse
from app.models import Bus
from app.config import logger

router = APIRouter(prefix="/buses", tags=["Buses"])


@router.get("", response_model=List[BusResponse])
def get_buses(
    include_inactive: bool = Query(False, description="Include inactive buses"),
    db: Session = Depends(get_db)
):
    """Get all buses"""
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


@router.post("", response_model=BusResponse, dependencies=[Depends(verify_api_key)])
def create_bus(bus: BusCreate, db: Session = Depends(get_db)):
    """Create a new bus (requires API key if configured)"""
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
    
    logger.info(f"Bus created: {new_bus.bus_code}")
    return BusResponse(
        id=new_bus.id,
        bus_code=new_bus.bus_code,
        plate_no=new_bus.plate_no,
        is_active=new_bus.is_active
    )


@router.put("/{bus_id}", response_model=BusResponse, dependencies=[Depends(verify_api_key)])
def update_bus(bus_id: int, bus: BusUpdate, db: Session = Depends(get_db)):
    """Update an existing bus (requires API key if configured)"""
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
    
    logger.info(f"Bus updated: {existing.bus_code}")
    return BusResponse(
        id=existing.id,
        bus_code=existing.bus_code,
        plate_no=existing.plate_no,
        is_active=existing.is_active
    )


@router.delete("/{bus_id}", dependencies=[Depends(verify_api_key)])
def delete_bus(bus_id: int, db: Session = Depends(get_db)):
    """Delete a bus (requires API key if configured)"""
    existing = db.query(Bus).filter(Bus.id == bus_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Bus not found")
    
    bus_code = existing.bus_code
    db.delete(existing)
    db.commit()
    
    logger.info(f"Bus deleted: {bus_code}")
    return {"status": "ok", "message": f"Bus {bus_code} deleted"}
