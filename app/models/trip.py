# BusTrip Model
from sqlalchemy import Column, Integer, String, Boolean, Date, Time, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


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
    arrival_start_time = Column(Time, nullable=False)  # Check-in window start
    arrival_end_time = Column(Time, nullable=False)  # Check-in window end
    is_active = Column(Boolean, default=True)

    # Relationships
    bus = relationship("Bus", back_populates="trips")
    scan_records = relationship("ScanRecord", back_populates="bus_trip", cascade="all, delete-orphan")
