# Bus Model
from sqlalchemy import Column, Integer, String, Boolean
from sqlalchemy.orm import relationship

from app.database import Base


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
