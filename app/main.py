# ============================================
# Bus Arrival Headcount Tracking System
# FastAPI Application Entry Point
# ============================================

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.config import ALLOWED_ORIGINS, logger
from app.database import init_db
from app.routers import health, checkin, stats, buses, trips, exports, qr_state

# Initialize FastAPI app
app = FastAPI(
    title="Bus Arrival Headcount Tracking System",
    description="API for tracking bus arrival headcount using QR codes and GPS",
    version="2.0.0"
)

# Enable CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files (HTML pages) from 'static' directory
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include routers
app.include_router(health.router)
app.include_router(checkin.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
app.include_router(buses.router, prefix="/api")
app.include_router(trips.router, prefix="/api")
app.include_router(exports.router, prefix="/api")
app.include_router(qr_state.router, prefix="/api/admin")

# Initialize database tables on startup
@app.on_event("startup")
def startup_event():
    logger.info("Initializing database...")
    init_db()
    logger.info("Application started successfully")
    logger.info(f"CORS configured with origins: {ALLOWED_ORIGINS}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
