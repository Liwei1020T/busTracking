# ScanRecord Model
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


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
    gps_accuracy = Column(Float, nullable=True)  # Accuracy in meters
    device_token = Column(String(100), nullable=True, index=True)  # Anonymous device identifier
    status = Column(String(50), nullable=False)  # success, duplicate, out_of_factory, invalid_time
    scan_type = Column(String(50), default="arrival")  # Currently only "arrival"

    # Relationship
    bus_trip = relationship("BusTrip", back_populates="scan_records")
