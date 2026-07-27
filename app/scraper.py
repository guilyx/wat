"""
Scraper service for fetching equipment and system data from Oryx.
Uses the oryx-wat-scraper library for scraping.

Oryx nests losses as ``country -> category -> model -> entry``. The two middle
levels map onto the two halves of this API:

- ``Equipment`` rows are **category** level ("Tanks"), which is what the
  ``EquipmentType`` enum enumerates and what clients filter on.
- ``System`` rows are **model** level ("T-62M"), one row per documented loss.
"""

from oryx_wat_scraper import OryxScraper as OryxScraperLib

COUNTRIES = ["russia", "ukraine"]


class OryxScraperWrapper:
    """Adapts oryx-wat-scraper output to the shapes the services persist."""

    def __init__(self):
        self.scraper = OryxScraperLib()

    def scrape_equipments(self) -> list[dict]:
        """
        Scrape daily equipment counts, aggregated by Oryx category.

        Category level rather than model level: ``Equipment.type`` is filtered
        against the ``EquipmentType`` enum ("Tanks", "Aircraft", ...), so
        storing model names here would make every type filter match nothing.
        """
        return [
            {
                "country": row["country"],
                "equipment_type": row["category"],
                "destroyed": row["destroyed"],
                "abandoned": row["abandoned"],
                "captured": row["captured"],
                "damaged": row["damaged"],
                "type_total": row["category_total"],
                "date_recorded": row["date_recorded"],
            }
            for row in self.scraper.get_category_daily_counts(countries=COUNTRIES)
        ]

    def scrape_all_equipments(self) -> list[dict]:
        """Scrape total equipment losses by Oryx category."""
        return [
            {
                "country": row["country"],
                "equipment_type": row["category"],
                "destroyed": row["destroyed"],
                "abandoned": row["abandoned"],
                "captured": row["captured"],
                "damaged": row["damaged"],
                "type_total": row["total"],
            }
            for row in self.scraper.get_category_totals(countries=COUNTRIES)
        ]

    def scrape_systems(self) -> list[dict]:
        """
        Scrape individual system losses (one row per documented loss).

        ``origin`` is empty: Oryx does not publish a country of origin per
        system. ``url`` is the evidence link, empty when Oryx did not link one.
        """
        return [
            {
                "country": entry.country,
                "origin": entry.origin,
                "system": entry.system,
                "status": entry.status,
                "url": entry.url or "",
                "date_recorded": entry.date_recorded,
            }
            for entry in self.scraper.get_system_entries(countries=COUNTRIES)
        ]

    def scrape_all_systems(self) -> list[dict]:
        """Scrape total losses per system (model)."""
        return [
            {
                "country": row["country"],
                "system": row["system"],
                "destroyed": row["destroyed"],
                "abandoned": row["abandoned"],
                "captured": row["captured"],
                "damaged": row["damaged"],
                "total": row["total"],
            }
            for row in self.scraper.get_totals_by_system(countries=COUNTRIES)
        ]

    def close(self):
        """Close the scraper."""
        self.scraper.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Alias for backward compatibility
OryxScraper = OryxScraperWrapper
