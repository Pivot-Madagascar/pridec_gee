import importlib
from datetime import date, datetime

import pytest

from pridec_gee import calc_date_range
from pridec_gee.gee.calc_date_range import enforce_two_month_lag


@pytest.fixture
def set_today(monkeypatch):
    """Fix the date that the module sees as today."""
    # import_module returns the module, not the function of the same name
    module = importlib.import_module("pridec_gee.gee.calc_date_range")

    def _set(*args):
        class FixedDatetime(datetime):
            @classmethod
            def today(cls):
                return cls(*args)

        monkeypatch.setattr(module, "datetime", FixedDatetime)

    return _set


@pytest.mark.parametrize(
    "reference, months_ago, start, end",
    [
        (datetime(2019, 12, 20), 3, "2019-09-01", "2019-11-30"),
        (datetime(2025, 2, 10), 3, "2024-11-01", "2025-01-31"),  # crosses a year
        (datetime(2025, 1, 15), 1, "2024-12-01", "2024-12-31"),  # January
        (datetime(2024, 3, 31), 1, "2024-02-01", "2024-02-29"),  # leap year
        (datetime(2025, 3, 31), 1, "2025-02-01", "2025-02-28"),  # not a leap year
        (datetime(2025, 6, 1), 2, "2025-04-01", "2025-05-31"),  # first of the month
        (datetime(2025, 6, 15), 24, "2023-06-01", "2025-05-31"),  # several years
        (date(2025, 6, 15), 2, "2025-04-01", "2025-05-31"),  # date, not datetime
    ],
)
def test_calc_date_range(reference, months_ago, start, end):
    assert calc_date_range(start_months_ago=months_ago, reference_date=reference) == {
        "start_date_gee": start,
        "end_date_gee": end,
    }


def test_calc_date_range_end_on_first_day():
    output = calc_date_range(
        start_months_ago=3, end_on_last_day=False, reference_date=datetime(2019, 12, 20)
    )
    assert output == {"start_date_gee": "2019-09-01", "end_date_gee": "2019-11-01"}


def test_calc_date_range_defaults_to_three_months_before_today(set_today):
    set_today(2025, 8, 20, 14, 30)
    assert calc_date_range() == {"start_date_gee": "2025-05-01", "end_date_gee": "2025-07-31"}


@pytest.mark.parametrize(
    "today, end, expected",
    [
        ((2025, 12, 15), "2025-11-30", "2025-10-01"),  # too recent: moved back
        ((2025, 12, 15), "2025-10-16", "2025-10-01"),  # one day too recent
        ((2025, 12, 15), "2025-10-15", "2025-10-15"),  # exactly two months: kept
        ((2025, 12, 15), "2025-06-30", "2025-06-30"),  # old enough: kept
        ((2025, 12, 1), "2025-11-30", "2025-09-01"),  # October is not yet two months old
        ((2026, 1, 20), "2025-12-31", "2025-11-01"),  # crosses a year
    ],
)
def test_enforce_two_month_lag(set_today, today, end, expected):
    set_today(*today, 9, 45)
    output = enforce_two_month_lag({"start_date_gee": "2025-01-01", "end_date_gee": end})
    assert output == {"start_date_gee": "2025-01-01", "end_date_gee": expected}


def test_enforce_two_month_lag_does_not_change_its_input(set_today):
    set_today(2025, 12, 15)
    date_range = {"start_date_gee": "2025-01-01", "end_date_gee": "2025-11-30"}
    enforce_two_month_lag(date_range)
    assert date_range["end_date_gee"] == "2025-11-30"
