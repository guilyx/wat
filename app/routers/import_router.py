from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.daily_losses_service import DailyLossesService
from app.services.equipments_service import EquipmentsService
from app.services.systems_service import SystemsService

router = APIRouter(prefix="/api/import", tags=["Import"])


@router.post("/equipments", summary="Import equipment data")
def import_equipments(
    db: Session = Depends(get_db),
):
    """Trigger import of equipment data from scraper."""
    try:
        service = EquipmentsService(db)
        service.import_equipments()
        return {"message": "Equipment data imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/all-equipments", summary="Import all equipment totals")
def import_all_equipments(
    db: Session = Depends(get_db),
):
    """Trigger import of all equipment totals from scraper."""
    try:
        service = EquipmentsService(db)
        service.import_all_equipments()
        return {"message": "All equipment data imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/systems", summary="Import system data")
def import_systems(
    db: Session = Depends(get_db),
):
    """Trigger import of system data from scraper."""
    try:
        service = SystemsService(db)
        service.import_systems()
        return {"message": "System data imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/all-systems", summary="Import all system totals")
def import_all_systems(
    db: Session = Depends(get_db),
):
    """Trigger import of all system totals from scraper."""
    try:
        service = SystemsService(db)
        service.import_all_systems()
        return {"message": "All system data imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/all", summary="Import all data")
def import_all(
    db: Session = Depends(get_db),
):
    """Trigger import of all new data from scraper (only dates we don't have yet)."""
    try:
        equipments_service = EquipmentsService(db)
        systems_service = SystemsService(db)

        # import_all=False means only import new dates
        equipments_service.import_equipments(import_all=False)
        equipments_service.import_all_equipments()
        systems_service.import_systems(import_all=False)
        systems_service.import_all_systems()
        DailyLossesService(db).import_daily_losses(import_all=False)

        return {"message": "All data imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/historical", summary="Import all historical data")
def import_historical(
    db: Session = Depends(get_db),
):
    """Trigger import of all historical data from scraper (ignores existing dates)."""
    try:
        equipments_service = EquipmentsService(db)
        systems_service = SystemsService(db)

        # import_all=True means import all data regardless of existing dates
        equipments_service.import_equipments(import_all=True)
        equipments_service.import_all_equipments()
        systems_service.import_systems(import_all=True)
        systems_service.import_all_systems()
        DailyLossesService(db).import_daily_losses(import_all=True)

        return {"message": "All historical data imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")


@router.post("/daily-losses", summary="Import the daily historical series")
def import_daily_losses(
    db: Session = Depends(get_db),
):
    """
    Trigger import of the daily historical series from the Google Sheet.

    Only imports dates the database does not already have. Use
    ``/api/import/historical`` to re-import everything.
    """
    try:
        DailyLossesService(db).import_daily_losses(import_all=False)
        return {"message": "Daily loss data imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")
