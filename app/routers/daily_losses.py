from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import Countries
from app.schemas import DailyLossesRequest, DailyLossResponse, DailyLossSeries
from app.services.daily_losses_service import DailyLossesService

router = APIRouter(prefix="/api/stats", tags=["Daily Losses"])


@router.post(
    "/daily-losses/{country}",
    response_model=list[DailyLossResponse],
    summary="Get the daily historical loss series",
)
def get_daily_losses(
    country: Countries = Path(..., description="Country filter, or 'all' for every side"),
    request: DailyLossesRequest | None = None,
    db: Session = Depends(get_db),
):
    """
    Get raw rows of the daily historical series, filtered by metric and date.

    This series comes from the maintained Google Sheet and runs back to
    2022-02-24. The equipment and system endpoints are Oryx-derived and only
    accumulate dates going forward, so this is the endpoint to chart history
    against.
    """
    service = DailyLossesService(db)
    try:
        return service.get_daily_losses(
            country=country,
            metrics=request.metrics if request else None,
            date=request.date if request else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post(
    "/daily-losses/{country}/series",
    response_model=list[DailyLossSeries],
    summary="Get the daily historical series, grouped per metric",
)
def get_daily_loss_series(
    country: Countries = Path(..., description="Country filter, or 'all' for every side"),
    request: DailyLossesRequest | None = None,
    db: Session = Depends(get_db),
):
    """
    The same data as the endpoint above, already grouped into one series per
    country/metric so consumers can plot it without regrouping.
    """
    service = DailyLossesService(db)
    try:
        return service.get_series(
            country=country,
            metrics=request.metrics if request else None,
            date=request.date if request else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get(
    "/daily-loss-metrics",
    response_model=list[dict],
    summary="Get available daily loss metrics",
)
def get_daily_loss_metrics(db: Session = Depends(get_db)):
    """Get the distinct metrics present in the daily series."""
    service = DailyLossesService(db)
    return service.get_metrics()
