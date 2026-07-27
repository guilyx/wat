"""
Tests for import endpoints.

The scraper is constructed inside the services, so it is patched there - the
import router itself never imports it.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.models import AllEquipment, AllSystem, DailyLoss, Equipment, System

EQUIPMENTS_SCRAPER = "app.services.equipments_service.OryxScraper"
SYSTEMS_SCRAPER = "app.services.systems_service.OryxScraper"
DAILY_LOSSES_SCRAPER = "app.services.daily_losses_service.GSheetsScraper"


def scraper_returning(**results):
    """Build a patchable scraper class whose context manager returns `results`."""
    scraper = MagicMock()
    for method, value in results.items():
        getattr(scraper, method).return_value = value

    scraper_class = MagicMock()
    scraper_class.return_value.__enter__.return_value = scraper
    return scraper_class


@pytest.mark.unit
def test_import_equipments(client, db_session):
    """Equipment rows are stored at category level, keyed by date."""
    scraper_class = scraper_returning(
        scrape_equipments=[
            {
                "country": "ukraine",
                "equipment_type": "Tanks",
                "destroyed": "10",
                "abandoned": "2",
                "captured": "5",
                "damaged": "3",
                "type_total": "20",
                "date_recorded": "2023-01-01",
            }
        ]
    )

    with patch(EQUIPMENTS_SCRAPER, scraper_class):
        response = client.post("/api/import/equipments")

    assert response.status_code == 200
    assert "successfully" in response.json()["message"].lower()

    stored = db_session.query(Equipment).all()
    assert len(stored) == 1
    assert stored[0].country == "ukraine"
    assert stored[0].type == "Tanks"
    assert stored[0].total == 20
    assert stored[0].date == "2023-01-01"


@pytest.mark.unit
def test_import_all_equipments(client, db_session):
    """Equipment totals are stored without a date."""
    scraper_class = scraper_returning(
        scrape_all_equipments=[
            {
                "country": "ukraine",
                "equipment_type": "Tanks",
                "destroyed": "100",
                "abandoned": "20",
                "captured": "50",
                "damaged": "30",
                "type_total": "200",
            }
        ]
    )

    with patch(EQUIPMENTS_SCRAPER, scraper_class):
        response = client.post("/api/import/all-equipments")

    assert response.status_code == 200

    stored = db_session.query(AllEquipment).all()
    assert len(stored) == 1
    assert stored[0].type == "Tanks"
    assert stored[0].total == 200


@pytest.mark.unit
def test_import_systems(client, db_session):
    """Individual system losses are persisted with their evidence URL."""
    scraper_class = scraper_returning(
        scrape_systems=[
            {
                "country": "ukraine",
                "origin": "",
                "system": "M1 Abrams",
                "status": "destroyed",
                "url": "https://example.com/1",
                "date_recorded": "2023-01-01",
            },
            {
                "country": "ukraine",
                "origin": "",
                "system": "M1 Abrams",
                "status": "captured",
                "url": "https://example.com/2",
                "date_recorded": "2023-01-01",
            },
        ]
    )

    with patch(SYSTEMS_SCRAPER, scraper_class):
        response = client.post("/api/import/systems")

    assert response.status_code == 200

    stored = db_session.query(System).all()
    assert len(stored) == 2
    assert {s.status for s in stored} == {"destroyed", "captured"}
    assert {s.system for s in stored} == {"M1 Abrams"}


@pytest.mark.unit
def test_import_all_systems(client, db_session):
    """System totals are stored per model."""
    scraper_class = scraper_returning(
        scrape_all_systems=[
            {
                "country": "ukraine",
                "system": "M1 Abrams",
                "destroyed": "5",
                "abandoned": "1",
                "captured": "2",
                "damaged": "1",
                "total": "9",
            }
        ]
    )

    with patch(SYSTEMS_SCRAPER, scraper_class):
        response = client.post("/api/import/all-systems")

    assert response.status_code == 200

    stored = db_session.query(AllSystem).all()
    assert len(stored) == 1
    assert stored[0].system == "M1 Abrams"
    assert stored[0].total == 9


@pytest.mark.unit
def test_import_all(client, db_session):
    """The combined import covers equipment, systems and the daily series."""
    equipments = scraper_returning(
        scrape_equipments=[
            {
                "country": "russia",
                "equipment_type": "Aircraft",
                "destroyed": "3",
                "abandoned": "0",
                "captured": "0",
                "damaged": "1",
                "type_total": "4",
                "date_recorded": "2023-01-02",
            }
        ],
        scrape_all_equipments=[],
    )
    systems = scraper_returning(
        scrape_systems=[
            {
                "country": "russia",
                "origin": "",
                "system": "Su-34",
                "status": "destroyed",
                "url": "https://example.com/3",
                "date_recorded": "2023-01-02",
            }
        ],
        scrape_all_systems=[],
    )

    daily = scraper_returning(
        scrape_daily_losses=[
            {"country": "russia", "date": "2023-01-02", "metric": "total", "value": 4},
        ]
    )

    with (
        patch(EQUIPMENTS_SCRAPER, equipments),
        patch(SYSTEMS_SCRAPER, systems),
        patch(DAILY_LOSSES_SCRAPER, daily),
    ):
        response = client.post("/api/import/all")

    assert response.status_code == 200
    assert "successfully" in response.json()["message"].lower()

    assert db_session.query(Equipment).count() == 1
    assert db_session.query(System).count() == 1
    assert db_session.query(DailyLoss).count() == 1


@pytest.mark.unit
def test_import_equipments_error(client, db_session):
    """A scraper failure surfaces as a 500 rather than a silent success."""
    scraper_class = MagicMock()
    scraper_class.return_value.__enter__.return_value.scrape_equipments.side_effect = Exception(
        "Scraper error"
    )

    with patch(EQUIPMENTS_SCRAPER, scraper_class):
        response = client.post("/api/import/equipments")

    assert response.status_code == 500
    detail = response.json()["detail"].lower()
    assert "error" in detail or "failed" in detail
