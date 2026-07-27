"""
FastAPI application for War Track Dashboard API.
"""

from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, SessionLocal, engine, settings
from app.routers import daily_losses, equipments, import_router, systems
from app.services.daily_losses_service import DailyLossesService
from app.services.equipments_service import EquipmentsService
from app.services.systems_service import SystemsService

# Initialize scheduler
scheduler = AsyncIOScheduler()


def import_all_data():
    """Import new data from the scraper (only dates we don't have yet)."""
    db = SessionLocal()
    try:
        equipments_service = EquipmentsService(db)
        systems_service = SystemsService(db)

        print("Running scheduled import (new data only)...")
        # import_all=False means only import new dates
        equipments_service.import_equipments(import_all=False)
        equipments_service.import_all_equipments()
        systems_service.import_systems(import_all=False)
        systems_service.import_all_systems()
        DailyLossesService(db).import_daily_losses(import_all=False)
        print("Scheduled import completed")
    except Exception as e:
        print(f"Error during scheduled import: {e}")
    finally:
        db.close()


def bootstrap_database():
    """
    Ensure tables exist and seed the database on first run.

    Skipped when ``auto_import_on_startup`` is off, which keeps import-time
    side effects out of environments with no database (notably the tests).
    """
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        from app.models import Equipment

        equipment_count = db.query(Equipment).count()
        if equipment_count:
            print(
                f"Database already has {equipment_count} equipment records - "
                "skipping historical import"
            )
            return

        print("Database is empty - importing historical data...")
        equipments_service = EquipmentsService(db)
        systems_service = SystemsService(db)

        try:
            print("Importing all historical equipment data...")
            equipments_service.import_equipments(import_all=True)
            equipments_service.import_all_equipments()
            print("Importing all historical system data...")
            systems_service.import_systems(import_all=True)
            systems_service.import_all_systems()
            print("Importing the daily historical series...")
            DailyLossesService(db).import_daily_losses(import_all=True)
            print("✓ Historical data import completed")
        except Exception as e:
            print(f"⚠ Warning: Failed to import historical data on startup: {e}")
            print("You can manually import using: python scripts/import_historical_data.py")
            print("Or via API: POST /api/import/historical")
    except Exception as e:
        print(f"⚠ Warning: Could not check database status: {e}")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifetime events for the application."""
    # Startup
    print("Starting War Track Dashboard API...")

    if settings.auto_import_on_startup:
        bootstrap_database()
    else:
        print("Startup import disabled - skipping database bootstrap")

    if settings.enable_scheduler:
        scheduler.add_job(
            import_all_data,
            trigger=CronTrigger(hour=13, minute=0),
            id="daily_import",
            name="Daily data import at 1 PM",
            replace_existing=True,
        )
        scheduler.start()
        print("Scheduler started - daily imports scheduled at 1 PM")

    yield

    # Shutdown
    print("Shutting down War Track Dashboard API...")
    if scheduler.running:
        scheduler.shutdown()


app = FastAPI(
    title="War Track Dashboard API",
    description="API for tracking war equipment and systems",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(equipments.router)
app.include_router(systems.router)
app.include_router(daily_losses.router)
app.include_router(import_router.router)


@app.get("/", tags=["Root"])
def root():
    """Root endpoint."""
    return {
        "message": "War Track Dashboard API",
        "version": "0.1.0",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health():
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
