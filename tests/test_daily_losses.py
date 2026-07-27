"""
Tests for the daily historical loss series.

This is the only real time series in the product: Oryx publishes a dateless
running snapshot, so the equipment and system tables can only accumulate dates
going forward, while this series comes from a sheet that runs back to
2022-02-24.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.enums import PER_COUNTRY_METRICS, SHARED_METRICS, DailyLossMetric
from app.models import DailyLoss

GSHEETS_SCRAPER = "app.services.daily_losses_service.GSheetsScraper"


@pytest.fixture
def seeded(db_session):
    """A short two-country series across three days."""
    rows = [
        ("russia", "2022-02-24", "total", 10.0),
        ("russia", "2022-02-25", "total", 30.0),
        ("russia", "2022-02-26", "total", 55.0),
        ("russia", "2022-02-24", "tanks", 5.0),
        ("russia", "2022-02-25", "tanks", 12.0),
        ("ukraine", "2022-02-24", "total", 4.0),
        ("ukraine", "2022-02-25", "total", 9.0),
        ("all", "2022-02-24", "ratio_ru_ua", 2.5),
    ]
    for country, date, metric, value in rows:
        db_session.add(DailyLoss(country=country, date=date, metric=metric, value=value))
    db_session.commit()
    return db_session


def scraper_returning(rows):
    """Build a patchable scraper class whose context manager returns `rows`."""
    scraper = MagicMock()
    scraper.scrape_daily_losses.return_value = rows

    scraper_class = MagicMock()
    scraper_class.return_value.__enter__.return_value = scraper
    return scraper_class


@pytest.mark.unit
def test_metric_split_covers_every_metric():
    """Every metric is either per-country or shared, and none is both."""
    assert set(PER_COUNTRY_METRICS) | set(SHARED_METRICS) == set(DailyLossMetric)
    assert not set(PER_COUNTRY_METRICS) & set(SHARED_METRICS)


@pytest.mark.unit
def test_get_daily_losses_by_country(client, seeded):
    response = client.post("/api/stats/daily-losses/russia", json={})

    assert response.status_code == 200
    data = response.json()
    assert {row["country"] for row in data} == {"russia"}
    assert len(data) == 5


@pytest.mark.unit
def test_all_country_returns_every_side(client, seeded):
    """'all' is not a filter value here - it means do not filter."""
    response = client.post("/api/stats/daily-losses/all", json={})

    assert response.status_code == 200
    assert {row["country"] for row in response.json()} == {"russia", "ukraine", "all"}


@pytest.mark.unit
def test_filter_by_metric(client, seeded):
    response = client.post(
        "/api/stats/daily-losses/russia",
        json={"metrics": [DailyLossMetric.TANKS.value]},
    )

    assert response.status_code == 200
    data = response.json()
    assert {row["metric"] for row in data} == {"tanks"}
    assert [row["value"] for row in data] == [5.0, 12.0]


@pytest.mark.unit
def test_filter_by_date_range_is_inclusive(client, seeded):
    response = client.post(
        "/api/stats/daily-losses/russia",
        json={"metrics": ["total"], "date": ["2022-02-24", "2022-02-25"]},
    )

    assert response.status_code == 200
    assert [row["date"] for row in response.json()] == ["2022-02-24", "2022-02-25"]


@pytest.mark.unit
def test_inverted_date_range_is_rejected(client, seeded):
    response = client.post(
        "/api/stats/daily-losses/russia",
        json={"date": ["2022-03-01", "2022-02-01"]},
    )

    assert response.status_code == 400
    assert "before end date" in response.json()["detail"]


@pytest.mark.unit
def test_series_endpoint_groups_by_metric(client, seeded):
    """Consumers get plot-ready series rather than flat rows to regroup."""
    response = client.post("/api/stats/daily-losses/russia/series", json={})

    assert response.status_code == 200
    series = {s["metric"]: s for s in response.json()}

    assert set(series) == {"total", "tanks"}
    assert series["total"]["country"] == "russia"
    assert [p["date"] for p in series["total"]["points"]] == [
        "2022-02-24",
        "2022-02-25",
        "2022-02-26",
    ]
    assert [p["value"] for p in series["total"]["points"]] == [10.0, 30.0, 55.0]


@pytest.mark.unit
def test_series_points_are_date_ordered(client, db_session):
    """Rows inserted out of order must still come back as an ordered series."""
    for date, value in [("2022-03-03", 3.0), ("2022-03-01", 1.0), ("2022-03-02", 2.0)]:
        db_session.add(DailyLoss(country="russia", date=date, metric="total", value=value))
    db_session.commit()

    response = client.post("/api/stats/daily-losses/russia/series", json={})

    points = response.json()[0]["points"]
    assert [p["value"] for p in points] == [1.0, 2.0, 3.0]


@pytest.mark.unit
def test_get_metrics(client, seeded):
    response = client.get("/api/stats/daily-loss-metrics")

    assert response.status_code == 200
    assert {row["metric"] for row in response.json()} == {"total", "tanks", "ratio_ru_ua"}


@pytest.mark.unit
def test_import_persists_rows(client, db_session):
    scraper_class = scraper_returning(
        [
            {"country": "russia", "date": "2022-02-24", "metric": "total", "value": 10},
            {"country": "russia", "date": "2022-02-24", "metric": "tanks", "value": 5},
            {"country": "all", "date": "2022-02-24", "metric": "ratio_ru_ua", "value": 2.5},
        ]
    )

    with patch(GSHEETS_SCRAPER, scraper_class):
        response = client.post("/api/import/daily-losses")

    assert response.status_code == 200

    stored = db_session.query(DailyLoss).all()
    assert len(stored) == 3
    assert {row.metric for row in stored} == {"total", "tanks", "ratio_ru_ua"}


@pytest.mark.unit
def test_import_skips_dates_already_stored(client, db_session):
    db_session.add(DailyLoss(country="russia", date="2022-02-24", metric="total", value=10.0))
    db_session.commit()

    scraper_class = scraper_returning(
        [
            {"country": "russia", "date": "2022-02-24", "metric": "total", "value": 999},
            {"country": "russia", "date": "2022-02-25", "metric": "total", "value": 30},
        ]
    )

    with patch(GSHEETS_SCRAPER, scraper_class):
        client.post("/api/import/daily-losses")

    stored = {row.date: row.value for row in db_session.query(DailyLoss).all()}
    # The already-known date keeps its value; only the new date is added.
    assert stored == {"2022-02-24": 10.0, "2022-02-25": 30.0}


@pytest.mark.unit
def test_import_upserts_when_reimporting_everything(client, db_session):
    """The historical re-import overwrites values for dates already stored."""
    db_session.add(DailyLoss(country="russia", date="2022-02-24", metric="total", value=10.0))
    db_session.commit()

    scraper_class = scraper_returning(
        [{"country": "russia", "date": "2022-02-24", "metric": "total", "value": 42}]
    )

    from app.services.daily_losses_service import DailyLossesService

    with patch(GSHEETS_SCRAPER, scraper_class):
        DailyLossesService(db_session).import_daily_losses(import_all=True)

    stored = db_session.query(DailyLoss).all()
    assert len(stored) == 1
    assert stored[0].value == 42.0


@pytest.mark.unit
def test_import_failure_surfaces_as_500(client, db_session):
    scraper_class = MagicMock()
    scraper_class.return_value.__enter__.return_value.scrape_daily_losses.side_effect = Exception(
        "sheet unavailable"
    )

    with patch(GSHEETS_SCRAPER, scraper_class):
        response = client.post("/api/import/daily-losses")

    assert response.status_code == 500
    assert "failed" in response.json()["detail"].lower()
