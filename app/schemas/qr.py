# QR State Schemas
from typing import Optional, List
from pydantic import BaseModel, Field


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
