# QR State Router
from fastapi import APIRouter

from app.schemas.qr import QRState
from app.utils.files import load_qr_state, save_qr_state

router = APIRouter(prefix="/qr-state", tags=["QR Generator"])


@router.get("", response_model=QRState)
def get_qr_state():
    """Retrieve persisted QR generator state"""
    state = load_qr_state()
    return state


@router.post("")
def set_qr_state(state: QRState):
    """Persist QR generator state to server storage"""
    path = save_qr_state(state)
    return {"status": "ok", "saved_path": path}
