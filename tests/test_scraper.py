"""
Tests for the scraper adapter.

The adapter's job is to map oryx-wat-scraper output onto the shapes the services
persist. Two mappings matter most and are asserted here:

- equipment rows must carry the Oryx **category** ("Tanks"), because that is
  what ``EquipmentType`` enumerates and what clients filter on;
- system rows must actually be produced - they were a hardcoded ``[]`` stub, so
  the entire systems half of the API returned nothing.
"""

from unittest.mock import patch

import pytest
from oryx_wat_scraper.models import SystemEntry

from app.enums import EquipmentType
from app.scraper import OryxScraper


@pytest.fixture
def library():
    """Patch out the underlying scraper library and hand back the mock."""
    with patch("app.scraper.OryxScraperLib") as scraper_lib:
        yield scraper_lib.return_value


@pytest.mark.unit
def test_scraper_context_manager(library):
    """The adapter closes the underlying scraper on exit."""
    with OryxScraper() as scraper:
        assert scraper is not None

    library.close.assert_called_once()


@pytest.mark.unit
def test_scrape_equipments_uses_categories(library):
    """Equipment rows are keyed by category, not by model."""
    library.get_category_daily_counts.return_value = [
        {
            "country": "russia",
            "category": "Tanks",
            "destroyed": 3,
            "abandoned": 0,
            "captured": 1,
            "damaged": 0,
            "category_total": 4,
            "date_recorded": "2023-01-01",
        }
    ]

    with OryxScraper() as scraper:
        data = scraper.scrape_equipments()

    assert data == [
        {
            "country": "russia",
            "equipment_type": "Tanks",
            "destroyed": 3,
            "abandoned": 0,
            "captured": 1,
            "damaged": 0,
            "type_total": 4,
            "date_recorded": "2023-01-01",
        }
    ]
    # The stored value must be a member of the enum clients filter against.
    assert data[0]["equipment_type"] == EquipmentType.TANKS.value


@pytest.mark.unit
def test_scrape_all_equipments_uses_categories(library):
    """Equipment totals are keyed by category and carry no date."""
    library.get_category_totals.return_value = [
        {
            "country": "ukraine",
            "category": "Aircraft",
            "destroyed": 10,
            "abandoned": 1,
            "captured": 2,
            "damaged": 3,
            "total": 16,
        }
    ]

    with OryxScraper() as scraper:
        data = scraper.scrape_all_equipments()

    assert data == [
        {
            "country": "ukraine",
            "equipment_type": "Aircraft",
            "destroyed": 10,
            "abandoned": 1,
            "captured": 2,
            "damaged": 3,
            "type_total": 16,
        }
    ]
    assert "date_recorded" not in data[0]


@pytest.mark.unit
def test_scrape_systems_returns_individual_losses(library):
    """Systems must yield real rows - this path used to be a hardcoded []."""
    library.get_system_entries.return_value = [
        SystemEntry(
            country="russia",
            system="T-62M",
            status="destroyed",
            origin="",
            category="Tanks",
            url="https://example.com/1",
            date_recorded="2023-01-01",
        ),
        SystemEntry(
            country="russia",
            system="T-62M",
            status="captured",
            origin="",
            category="Tanks",
            url=None,
            date_recorded="2023-01-01",
        ),
    ]

    with OryxScraper() as scraper:
        data = scraper.scrape_systems()

    assert len(data) == 2
    assert data[0] == {
        "country": "russia",
        "origin": "",
        "system": "T-62M",
        "status": "destroyed",
        "url": "https://example.com/1",
        "date_recorded": "2023-01-01",
    }
    # System.url is non-nullable, so a missing evidence link becomes "".
    assert data[1]["url"] == ""


@pytest.mark.unit
def test_scrape_all_systems_returns_totals_per_model(library):
    """System totals must yield real rows - also formerly a hardcoded []."""
    library.get_totals_by_system.return_value = [
        {
            "country": "russia",
            "system": "T-62M",
            "destroyed": 2,
            "abandoned": 0,
            "captured": 1,
            "damaged": 0,
            "total": 3,
        }
    ]

    with OryxScraper() as scraper:
        data = scraper.scrape_all_systems()

    assert data == [
        {
            "country": "russia",
            "system": "T-62M",
            "destroyed": 2,
            "abandoned": 0,
            "captured": 1,
            "damaged": 0,
            "total": 3,
        }
    ]


@pytest.mark.unit
def test_scraper_requests_both_countries(library):
    """Every scrape covers Russia and Ukraine."""
    library.get_category_daily_counts.return_value = []
    library.get_system_entries.return_value = []

    with OryxScraper() as scraper:
        scraper.scrape_equipments()
        scraper.scrape_systems()

    for call in (
        library.get_category_daily_counts.call_args,
        library.get_system_entries.call_args,
    ):
        assert call.kwargs["countries"] == ["russia", "ukraine"]
