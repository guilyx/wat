from collections import defaultdict

from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.enums import Countries, DailyLossMetric
from app.gsheets import GSheetsScraper
from app.models import DailyLoss
from app.schemas import DailyLossPoint, DailyLossResponse, DailyLossSeries


class DailyLossesService:
    def __init__(self, db: Session):
        self.db = db

    def _query(
        self,
        country: Countries | None = None,
        metrics: list[DailyLossMetric] | None = None,
        date: list[str] | None = None,
    ):
        query = self.db.query(DailyLoss)

        if country and country != Countries.ALL:
            query = query.filter(DailyLoss.country.ilike(country.value))

        if metrics:
            query = query.filter(DailyLoss.metric.in_([m.value for m in metrics]))

        if date and len(date) == 2:
            start_date, end_date = date
            if start_date > end_date:
                raise ValueError("Start date should be before end date, please correct")
            query = query.filter(and_(DailyLoss.date >= start_date, DailyLoss.date <= end_date))

        return query.order_by(DailyLoss.country, DailyLoss.metric, DailyLoss.date)

    def get_daily_losses(
        self,
        country: Countries,
        metrics: list[DailyLossMetric] | None = None,
        date: list[str] | None = None,
    ) -> list[DailyLossResponse]:
        """Get raw daily loss rows with filters."""
        results = self._query(country=country, metrics=metrics, date=date).all()
        return [DailyLossResponse.model_validate(r) for r in results]

    def get_series(
        self,
        country: Countries,
        metrics: list[DailyLossMetric] | None = None,
        date: list[str] | None = None,
    ) -> list[DailyLossSeries]:
        """
        Get daily losses already grouped into one series per country/metric.

        Saves every consumer from regrouping flat rows before plotting them.
        """
        grouped: dict[tuple[str, str], list[DailyLossPoint]] = defaultdict(list)

        for row in self._query(country=country, metrics=metrics, date=date).all():
            grouped[(row.country, row.metric)].append(
                DailyLossPoint(date=row.date, value=row.value)
            )

        return [
            DailyLossSeries(country=country_name, metric=metric, points=points)
            for (country_name, metric), points in grouped.items()
        ]

    def get_metrics(self) -> list[dict]:
        """Get the distinct metrics present in the database."""
        results = self.db.query(DailyLoss.metric).distinct().order_by(DailyLoss.metric).all()
        return [{"metric": r[0]} for r in results]

    def import_daily_losses(self, import_all: bool = False):
        """
        Import the historical series from the Google Sheet.

        Args:
            import_all: If True, re-import every date. If False (default), only
                        import dates the database does not already have.
        """
        from app.utils import upsert_daily_loss

        existing_dates: set[str] = set()
        if not import_all:
            existing_dates = {
                record[0] for record in self.db.query(DailyLoss.date).distinct().all()
            }

        with GSheetsScraper() as scraper:
            data = scraper.scrape_daily_losses()

        new_data = (
            data
            if import_all
            else [item for item in data if item.get("date") not in existing_dates]
        )

        if not new_data:
            print(f"No new daily loss data to import (existing dates: {len(existing_dates)})")
            return

        print(f"Importing {len(new_data)} new daily loss records...")

        for item in new_data:
            upsert_daily_loss(
                self.db,
                {
                    "country": item.get("country", ""),
                    "date": item.get("date", ""),
                    "metric": item.get("metric", ""),
                    "value": float(item.get("value", 0) or 0),
                },
                DailyLoss,
            )

        self.db.commit()
        print(f"✓ Successfully imported {len(new_data)} daily loss records")
