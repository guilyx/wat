"""
Adapter for the historical daily loss series.

Uses the gsheets-wat-scraper library, which reads the maintained Google Sheet.

Where Oryx publishes a running snapshot with no per-loss date - so the
equipment and system tables can only accumulate a series going forward - this
sheet is a genuine daily series back to 2022-02-24, and is the source for
historical backfill.
"""

from typing import Any

from gsheets_wat_scraper import GoogleSheetsScraper

from app.enums import PER_COUNTRY_METRICS, SHARED_METRICS, Countries

#: Sides the sheet records per-country metrics for.
COUNTRIES = (Countries.RUSSIA, Countries.UKRAINE)


class GSheetsScraperWrapper:
    """Flattens the sheet's wide rows into (country, date, metric, value)."""

    def __init__(self, quiet: bool = True):
        self.scraper = GoogleSheetsScraper(quiet=quiet)

    def scrape_daily_losses(self) -> list[dict[str, Any]]:
        """
        Scrape the full daily series.

        The sheet is wide - one column per country/metric pair, plus a handful
        that belong to neither side. Both are flattened to one row per
        (country, date, metric); the unattributable ones are filed under
        country "all".

        Returns:
            List of dicts with keys: country, date, metric, value
        """
        rows: list[dict[str, Any]] = []

        for day in self.scraper.get_daily_losses():
            for country in COUNTRIES:
                for metric in PER_COUNTRY_METRICS:
                    value = getattr(day, f"{country.value}_{metric.value}", None)
                    if value is None:
                        continue
                    rows.append(
                        {
                            "country": country.value,
                            "date": day.date,
                            "metric": metric.value,
                            "value": float(value),
                        }
                    )

            for metric in SHARED_METRICS:
                value = getattr(day, metric.value, None)
                if value is None:
                    continue
                rows.append(
                    {
                        "country": Countries.ALL.value,
                        "date": day.date,
                        "metric": metric.value,
                        "value": float(value),
                    }
                )

        return rows

    def close(self):
        """Close the scraper."""
        self.scraper.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Alias matching the naming of the Oryx adapter.
GSheetsScraper = GSheetsScraperWrapper
