# File utilities
import os
import json
import base64
import re

from app.config import GENERATED_DIR, QR_STATE_FILE
from app.schemas.qr import QRState, QRCodeEntry


def save_generated_file(filename: str, content: str) -> str:
    """
    Save generated content into the shared folder so it can be accessed from the system.
    Files are served under /static/generated_files when using the default directory.
    """
    filepath = os.path.join(GENERATED_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath


def load_qr_state() -> QRState:
    """Load QR generator state from disk"""
    if os.path.exists(QR_STATE_FILE):
        with open(QR_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return QRState(**data)
    return QRState()


def save_qr_state(state: QRState) -> str:
    """Persist QR generator state to disk"""
    # Process entries to save QR images
    for entry in state.entries:
        if entry.qr_data_url and not entry.qr_file_path:
            # Extract base64 data from data URL
            match = re.match(r"data:image/png;base64,(.+)", entry.qr_data_url)
            if match:
                img_data = base64.b64decode(match.group(1))
                filename = f"qr_{entry.bus_id}.png"
                filepath = os.path.join(GENERATED_DIR, filename)
                with open(filepath, "wb") as f:
                    f.write(img_data)
                entry.qr_file_path = filepath
                entry.qr_file_url = f"/static/generated_files/{filename}"
    
    # Save state to JSON
    with open(QR_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state.model_dump(), f, indent=2)
    
    return QR_STATE_FILE
