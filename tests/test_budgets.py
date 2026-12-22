from datetime import date
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import Budget
from app.services.budget_service import (
    calculate_budget_status,
    get_budget_alerts,
    get_budget_overview,
    save_budget,
)


@pytest.mark.parametrize(
    "spent, status, percent, remaining",
    [
        ("0", "ok", Decimal("0.0"), Decimal("1000")),
        ("799", "ok", Decimal("79.9"), Decimal("201")),
        ("800", "warning", Decimal("80.0"), Decimal("200")),
        ("1000", "warning", Decimal("100.0"), Decimal("0")),
        ("1000.01", "exceeded", Decimal("100.0"), Decimal("-0.01")),
    ],
)
def test_budget_status_thresholds(spent, status, percent, remaining):
    result = calculate_budget_status(Decimal("1000"), Decimal(spent))
    assert result["status"] == status
    assert result["percent"] == percent
    assert result["remaining"] == remaining


def test_progress_bar_never_exceeds_100_percent():
    result = calculate_budget_status(Decimal("1000"), Decimal("1500"))
    assert result["percent"] == Decimal("150.0")
    assert result["bar_percent"] == Decimal("100")


def test_overview_combines_overall_and_category_budgets(
    app, existing_user, add_transaction, category_id
):
    month = date.today().replace(day=1)
    add_transaction("Lunch", "1000", "expense", "Food")
    add_transaction("Shoes", "3000", "expense", "Shopping")

    with app.app_context():
        save_budget(existing_user, month, None, Decimal("7000"))
        save_budget(existing_user, month, category_id("Shopping", "expense"), Decimal("2500"))
        overview = get_budget_overview(existing_user, month)
        alerts = get_budget_alerts(existing_user, month)

    overall, shopping = overview["items"]  # overall hamesha pehle
    assert overall["is_overall"] is True
    assert overall["spent"] == Decimal("4000")
    assert overall["status"] == "ok"

    assert shopping["name"] == "Shopping"
    assert shopping["percent"] == Decimal("120.0")
    assert shopping["remaining"] == Decimal("-500")
    assert shopping["status"] == "exceeded"

    assert [alert["name"] for alert in alerts] == ["Shopping"]


def test_budget_ignores_income_and_other_months(app, existing_user, add_transaction, category_id):
    month = date.today().replace(day=1)
    add_transaction("Pay", "9999", "income", "Salary")
    add_transaction("Old food", "500", "expense", "Food", on=date(2020, 1, 10))

    with app.app_context():
        save_budget(existing_user, month, category_id("Food", "expense"), Decimal("1000"))
        item = get_budget_overview(existing_user, month)["items"][0]

    assert item["spent"] == Decimal("0")


def test_save_budget_is_upsert_for_overall_budget(app, existing_user):
    month = date.today().replace(day=1)
    with app.app_context():
        assert save_budget(existing_user, month, None, Decimal("5000")) is True
        assert save_budget(existing_user, month, None, Decimal("6000")) is False

        budgets = db.session.scalars(db.select(Budget)).all()
        assert len(budgets) == 1
        assert budgets[0].amount == Decimal("6000")


def test_save_budget_is_upsert_for_category_budget(app, existing_user, category_id):
    month = date.today().replace(day=1)
    food = category_id("Food", "expense")
    with app.app_context():
        assert save_budget(existing_user, month, food, Decimal("1000")) is True
        assert save_budget(existing_user, month, food, Decimal("1500")) is False
        assert len(db.session.scalars(db.select(Budget)).all()) == 1


def test_post_budget_creates_then_updates(client, count_rows):
    data = {"month": "2026-12", "category_id": "0", "amount": "7000"}

    first = client.post("/budgets/", data=data)
    assert first.status_code == 302
    assert "month=2026-12" in first.headers["Location"]
    assert count_rows(Budget) == 1

    data["amount"] = "8000"
    second = client.post("/budgets/", data=data, follow_redirects=True)
    assert "Budget updated." in second.get_data(as_text=True)
    assert count_rows(Budget) == 1  # duplicate nahi bana


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"month": "2026-99"}, "Enter a valid month."),
        ({"month": ""}, "Select a month."),
        ({"amount": ""}, "Amount is required."),
        ({"amount": "0"}, "Amount must be greater than zero."),
        ({"amount": "10.555"}, "Amount can have at most 2 decimal places."),
        ({"category_id": "9999"}, "Not a valid choice."),
        ({"category_id": "abc"}, None),
    ],
)
def test_invalid_budget_is_rejected(client, count_rows, overrides, message):
    data = {"month": "2026-12", "category_id": "0", "amount": "1000", **overrides}
    response = client.post("/budgets/", data=data)

    assert response.status_code == 200
    if message:
        assert message in response.get_data(as_text=True)
    assert count_rows(Budget) == 0


def test_income_category_cannot_have_budget(client, category_id, count_rows):
    data = {"month": "2026-12", "category_id": str(category_id("Salary", "income")), "amount": "1000"}
    assert client.post("/budgets/", data=data).status_code == 200
    assert count_rows(Budget) == 0


def test_delete_budget(app, client, existing_user, count_rows):
    with app.app_context():
        save_budget(existing_user, date(2026, 12, 1), None, Decimal("5000"))
        budget_id = db.session.scalar(db.select(Budget.id))

    assert client.get(f"/budgets/{budget_id}/delete").status_code == 405
    assert client.post(f"/budgets/{budget_id}/delete").status_code == 302
    assert count_rows(Budget) == 0
    assert client.post("/budgets/9999/delete").status_code == 404


def test_dashboard_shows_exceeded_budget_alert(
    app, client, existing_user, add_transaction, category_id
):
    add_transaction("Shoes", "3000", "expense", "Shopping")
    with app.app_context():
        save_budget(
            existing_user,
            date.today().replace(day=1),
            category_id("Shopping", "expense"),
            Decimal("2000"),
        )

    body = client.get("/").get_data(as_text=True)
    assert "exceeded" in body
    assert "over by ₹1,000.00" in body