# ============================================
# Database Module
# ============================================
# SQLAlchemy engine, session, and base configuration

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.config import DATABASE_URL

# Create database engine with appropriate settings
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for ORM models
Base = declarative_base()


def init_db():
    """Initialize database tables"""
    from app.models import Bus, BusTrip, ScanRecord  # noqa: F401
    Base.metadata.create_all(bind=engine)
