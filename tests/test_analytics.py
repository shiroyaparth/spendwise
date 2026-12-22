from datetime import date

import pytest

from app.services.analytics_service import (
    get_daily_spending,
    get_monthly_summary,
    parse_month,
)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("2026-12", date(2026, 12, 1)),
        ("2026-01", date(2026, 1, 1)),
        ("2026-13", None),
        ("garbage", None),
        ("", None),
        (None, None),
        ("1999-01", None),
        ("2101-01", None),
    ],
)
def test_parse_month(value, expected):
    assert parse_month(value) == expected


def test_monthly_summary_fills_missing_months_with_zero(app, existing_user, add_transaction):
    add_transaction("Old Salary", "40000", "income", "Salary", on=date(2026, 11, 10))
    add_transaction("Rent", "8000", "expense", "Bills", on=date(2026, 11, 5))

    with app.app_context():
        data = get_monthly_summary(existing_user, 3, today=date(2026, 12, 19))

    assert data["labels"] == ["Oct 2026", "Nov 2026", "Dec 2026"]
    assert data["income"] == [0.0, 40000.0, 0.0]
    assert data["expense"] == [0.0, 8000.0, 0.0]


def test_monthly_summary_crosses_year_boundary(app, existing_user):
    with app.app_context():
        data = get_monthly_summary(existing_user, 3, today=date(2027, 1, 15))
    assert data["labels"] == ["Nov 2026", "Dec 2026", "Jan 2027"]


def test_daily_spending_covers_every_day_of_month(app, existing_user, add_transaction):
    add_transaction("Dinner", "250.50", "expense", "Food", on=date(2026, 12, 19))
    add_transaction("Pay", "999", "income", "Salary", on=date(2026, 12, 19))  # income count nahi hoti

    with app.app_context():
        data = get_daily_spending(existing_user, date(2026, 12, 1))

    assert len(data["labels"]) == 31
    assert data["values"][18] == 250.5
    assert sum(data["values"]) == 250.5
    assert data["month_label"] == "December 2026"


def test_daily_spending_handles_leap_year(app, existing_user):
    with app.app_context():
        assert len(get_daily_spending(existing_user, date(2028, 2, 1))["labels"]) == 29
        assert len(get_daily_spending(existing_user, date(2027, 2, 1))["labels"]) == 28