"""
Tests for the Google Sheets adapter.

The sheet is wide - one column per country/metric pair - and this adapter's
whole job is flattening that into (country, date, metric, value) rows.
"""

from unittest.mock import patch

import pytest
from gsheets_wat_scraper import DailyLosses

from app.gsheets import GSheetsScraper


def make_day(**overrides):
    """Build a DailyLosses with every required field defaulted to zero."""
    from dataclasses import fields

    values = {}
    for field in fields(DailyLosses):
        if field.name == "date":
            values[field.name] = "2022-02-24"
        elif field.default is not None and field.default is not field.default_factory:
            values[field.name] = 0
        else:
            values[field.name] = 0
    values.update(overrides)
    return DailyLosses(**values)


@pytest.fixture
def rows():
    day = make_day(
        date="2022-02-24",
        russia_total=100,
        ukraine_total=40,
        russia_tanks=10,
        ukraine_tanks=4,
        ratio_ru_ua=2.5,
        unhcr_ukraine_refugees=1000.0,
    )

    with patch("app.gsheets.GoogleSheetsScraper") as scraper_lib:
        scraper_lib.return_value.get_daily_losses.return_value = [day]
        with GSheetsScraper() as scraper:
            yield scraper.scrape_daily_losses()


@pytest.mark.unit
def test_per_country_metrics_are_attributed_to_their_side(rows):
    by_key = {(r["country"], r["metric"]): r["value"] for r in rows}

    assert by_key[("russia", "total")] == 100.0
    assert by_key[("ukraine", "total")] == 40.0
    assert by_key[("russia", "tanks")] == 10.0
    assert by_key[("ukraine", "tanks")] == 4.0


@pytest.mark.unit
def test_shared_metrics_are_filed_under_all(rows):
    """Ratios and refugee counts belong to no single side."""
    by_key = {(r["country"], r["metric"]): r["value"] for r in rows}

    assert by_key[("all", "ratio_ru_ua")] == 2.5
    assert by_key[("all", "unhcr_ukraine_refugees")] == 1000.0
    assert not any(r["country"] != "all" and r["metric"] == "ratio_ru_ua" for r in rows)


@pytest.mark.unit
def test_every_row_carries_the_days_date(rows):
    assert {r["date"] for r in rows} == {"2022-02-24"}


@pytest.mark.unit
def test_values_are_floats(rows):
    """The column is DOUBLE PRECISION; ints must not sneak through."""
    assert all(isinstance(r["value"], float) for r in rows)


@pytest.mark.unit
def test_missing_optional_metrics_are_skipped():
    """A blank optional cell is absent, not zero."""
    day = make_day(unhcr_ukraine_border=None, unhcr_ukraine_refugees=None)

    with patch("app.gsheets.GoogleSheetsScraper") as scraper_lib:
        scraper_lib.return_value.get_daily_losses.return_value = [day]
        with GSheetsScraper() as scraper:
            rows = scraper.scrape_daily_losses()

    metrics = {r["metric"] for r in rows}
    assert "unhcr_ukraine_border" not in metrics
    assert "unhcr_ukraine_refugees" not in metrics


@pytest.mark.unit
def test_adapter_closes_the_scraper():
    with patch("app.gsheets.GoogleSheetsScraper") as scraper_lib:
        scraper_lib.return_value.get_daily_losses.return_value = []
        with GSheetsScraper():
            pass

    scraper_lib.return_value.close.assert_called_once()
