from datetime import date
from decimal import Decimal

import pytest

from app.services.dashboard_service import (
    calculate_balance,
    calculate_savings_percentage,
    get_dashboard_summary,
    get_date_range,
    normalize_period,
)


@pytest.mark.parametrize(
    "income, expense, expected",
    [
        ("60000", "6000", Decimal("90.0")),
        ("60000", "106500", Decimal("-77.5")),
        ("0", "500", None),
        ("0", "0", None),
        ("1000", "0", Decimal("100.0")),
    ],
)
def test_savings_percentage(income, expense, expected):
    assert calculate_savings_percentage(Decimal(income), Decimal(expense)) == expected


def test_balance_can_be_negative():
    assert calculate_balance(Decimal("100"), Decimal("150")) == Decimal("-50")


def test_date_range_handles_december_and_february():
    assert get_date_range("month", date(2026, 12, 25)) == (date(2026, 12, 1), date(2027, 1, 1))
    assert get_date_range("month", date(2026, 2, 10)) == (date(2026, 2, 1), date(2026, 3, 1))
    assert get_date_range("all") == (None, None)


def test_normalize_period_whitelists_values():
    assert normalize_period("month") == "month"
    assert normalize_period("garbage") == "all"
    assert normalize_period(None) == "all"


def test_summary_of_empty_database(app, existing_user):
    with app.app_context():
        summary = get_dashboard_summary(existing_user, "all")

    assert summary["total_income"] == Decimal("0")
    assert summary["total_expense"] == Decimal("0")
    assert summary["savings_percentage"] is None
    assert summary["highest_category"] is None
    assert summary["recent_transactions"] == []


@pytest.fixture
def known_data(add_transaction):
    add_transaction("Salary", "50000", "income", "Salary")
    add_transaction("Project", "10000", "income", "Freelancing")
    add_transaction("Lunch", "250.50", "expense", "Food")
    add_transaction("Dinner", "749.50", "expense", "Food")
    add_transaction("Shoes", "3000", "expense", "Shopping")
    add_transaction("Electricity", "2000", "expense", "Bills")


def test_summary_matches_known_data(app, existing_user, known_data):
    with app.app_context():
        summary = get_dashboard_summary(existing_user, "all")

    assert summary["total_income"] == Decimal("60000")
    assert summary["total_expense"] == Decimal("6000")
    assert summary["balance"] == Decimal("54000")
    assert summary["savings_percentage"] == Decimal("90.0")
    assert summary["highest_category"]["name"] == "Shopping"
    assert summary["highest_category"]["total"] == Decimal("3000")


def test_recent_transactions_limited_to_five(app, existing_user, add_transaction):
    for number in range(7):
        add_transaction(title=f"Item {number}")

    with app.app_context():
        summary = get_dashboard_summary(existing_user, "all")
    assert len(summary["recent_transactions"]) == 5


def test_month_period_excludes_old_transactions(app, existing_user, add_transaction):
    add_transaction("Old expense", "500", "expense", "Entertainment", on=date(2020, 1, 15))
    add_transaction("Current expense", "100", "expense", "Food")

    with app.app_context():
        all_time = get_dashboard_summary(existing_user, "all")
        this_month = get_dashboard_summary(existing_user, "month")

    assert all_time["total_expense"] == Decimal("600")
    assert this_month["total_expense"] == Decimal("100")


def test_dashboard_page_shows_database_numbers(client, known_data):
    body = client.get("/").get_data(as_text=True)
    assert "₹60,000.00" in body
    assert "₹54,000.00" in body
    assert "90.0%" in body
    assert "Shopping" in body


def test_dashboard_shows_negative_balance_and_savings(client, add_transaction):
    add_transaction("Pay", "60000", "income", "Salary")
    add_transaction("Laptop", "106500", "expense", "Shopping")

    body = client.get("/").get_data(as_text=True)
    assert "-₹46,500.00" in body
    assert "-77.5%" in body


def test_dashboard_with_no_income_shows_dash_not_zero_percent(client, add_transaction):
    add_transaction("Snack", "50", "expense", "Food")
    body = client.get("/").get_data(as_text=True)
    assert "0%" not in body.split("Savings %")[1].split("</div>")[1]