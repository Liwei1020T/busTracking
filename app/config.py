# ============================================
# Configuration Module
# ============================================
# All environment variables and configuration constants

import os
import logging
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ============================================
# Logging Configuration
# ============================================
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("bus_tracking")

# ============================================
# Security Configuration
# ============================================
API_SECRET_KEY = os.getenv("API_SECRET_KEY", None)
ALLOWED_ORIGINS = [origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",")]

# ============================================
# Factory Geofence Configuration
# ============================================
# These coordinates define the center of the factory area
# Only scans within FACTORY_RADIUS_METERS will be accepted
FACTORY_LAT = float(os.getenv("FACTORY_LAT", "3.1234"))
FACTORY_LNG = float(os.getenv("FACTORY_LNG", "101.5678"))
FACTORY_RADIUS_METERS = float(os.getenv("FACTORY_RADIUS_METERS", "100"))

# ============================================
# Timezone Configuration
# ============================================
# All date/time operations use this timezone
TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "Asia/Kuala_Lumpur"))

# ============================================
# Database Configuration
# ============================================
# Supports both SQLite (local) and PostgreSQL (production)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./bus_headcount.db")

# Handle PostgreSQL URL format from Render/Supabase
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# ============================================
# File Storage Configuration
# ============================================
# Local folder to store generated files (CSV exports, QR images, etc.)
GENERATED_DIR = os.getenv("GENERATED_DIR", "generated_files")
os.makedirs(GENERATED_DIR, exist_ok=True)
QR_STATE_FILE = os.path.join(GENERATED_DIR, "qr_state.json")
