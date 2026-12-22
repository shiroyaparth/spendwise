from datetime import date
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import Budget, Transaction
from app.services.budget_service import get_budget_overview, save_budget


# ---------- transactions ----------

def test_list_shows_only_own_transactions(client, other_client, other_user, add_transaction):
    add_transaction("Alpha purchase")
    add_transaction("Beta purchase", owner=other_user)

    mine = client.get("/transactions/").get_data(as_text=True)
    theirs = other_client.get("/transactions/").get_data(as_text=True)

    assert "Alpha purchase" in mine and "Beta purchase" not in mine
    assert "Beta purchase" in theirs and "Alpha purchase" not in theirs


def test_dashboard_numbers_are_per_user(client, other_client, add_transaction):
    add_transaction("Big salary", "123456", "income", "Salary")

    assert "₹123,456.00" in client.get("/").get_data(as_text=True)

    other_body = other_client.get("/").get_data(as_text=True)
    assert "₹123,456.00" not in other_body
    assert "Big salary" not in other_body
    assert "No transactions yet" in other_body


def test_filtered_totals_are_per_user(client, other_client, add_transaction):
    add_transaction("Alpha purchase", "777", "expense", "Food")
    body = other_client.get("/transactions/", query_string={"q": "Alpha"}).get_data(as_text=True)
    assert "No transactions match your filters." in body
    assert "₹777.00" not in body


def test_csv_export_contains_only_own_rows(other_client, add_transaction):
    add_transaction("Alpha purchase")
    text = other_client.get("/transactions/export").get_data(as_text=True)
    assert "Alpha purchase" not in text
    assert len(text.lstrip("\ufeff").strip().splitlines()) == 1  # sirf header


def test_analytics_json_is_per_user(other_client, add_transaction):
    add_transaction("Alpha purchase", "500", "expense", "Shopping")

    categories = other_client.get("/analytics/data/categories").get_json()
    assert categories == {"labels": [], "values": []}
    assert sum(other_client.get("/analytics/data/daily").get_json()["values"]) == 0
    assert sum(other_client.get("/analytics/data/monthly").get_json()["expense"]) == 0


def test_form_created_transaction_belongs_to_current_user(
    app, client, existing_user, expense_form
):
    client.post("/transactions/add", data=expense_form)
    with app.app_context():
        assert db.session.scalar(db.select(Transaction.user_id)) == existing_user


def test_user_id_in_form_data_is_ignored(app, client, existing_user, other_user, expense_form):
    client.post("/transactions/add", data={**expense_form, "user_id": str(other_user)})
    with app.app_context():
        assert db.session.scalar(db.select(Transaction.user_id)) == existing_user


def test_cannot_view_edit_or_delete_another_users_transaction(
    app, other_client, add_transaction, expense_form, count_rows
):
    transaction_id = add_transaction("Alpha purchase", "100")

    assert other_client.get(f"/transactions/{transaction_id}/edit").status_code == 404
    edit = other_client.post(
        f"/transactions/{transaction_id}/edit", data={**expense_form, "title": "Hacked"}
    )
    assert edit.status_code == 404
    assert other_client.post(f"/transactions/{transaction_id}/delete").status_code == 404

    with app.app_context():
        transaction = db.session.get(Transaction, transaction_id)
        assert transaction is not None
        assert transaction.title == "Alpha purchase"
        assert transaction.amount == Decimal("100.00")
    assert count_rows(Transaction) == 1


# ---------- budgets ----------

def test_budget_overview_and_spending_are_per_user(
    app, existing_user, other_user, add_transaction
):
    month = date.today().replace(day=1)
    add_transaction("Big spend", "5000", "expense", "Food")  # pehle user ka kharch

    with app.app_context():
        save_budget(other_user, month, None, Decimal("1000"))
        assert get_budget_overview(existing_user, month)["items"] == []
        item = get_budget_overview(other_user, month)["items"][0]

    assert item["spent"] == Decimal("0")  # doosre ka kharch mere budget mein nahi


def test_each_user_can_have_own_overall_budget_for_same_month(app, existing_user, other_user):
    month = date.today().replace(day=1)
    with app.app_context():
        assert save_budget(existing_user, month, None, Decimal("5000")) is True
        assert save_budget(other_user, month, None, Decimal("9000")) is True  # conflict nahi

        assert save_budget(existing_user, month, None, Decimal("6000")) is False  # apna update

        amounts = {
            budget.user_id: budget.amount for budget in db.session.scalars(db.select(Budget))
        }
    assert amounts == {existing_user: Decimal("6000"), other_user: Decimal("9000")}


def test_budgets_page_lists_only_own_budgets(app, client, other_client, other_user):
    month = date.today().replace(day=1)
    with app.app_context():
        save_budget(other_user, month, None, Decimal("424242"))

    assert "₹424,242.00" not in client.get("/budgets/").get_data(as_text=True)
    assert "₹424,242.00" in other_client.get("/budgets/").get_data(as_text=True)


def test_cannot_delete_another_users_budget(app, client, other_user, count_rows):
    with app.app_context():
        save_budget(other_user, date(2026, 12, 1), None, Decimal("5000"))
        budget_id = db.session.scalar(db.select(Budget.id))

    assert client.post(f"/budgets/{budget_id}/delete").status_code == 404
    assert count_rows(Budget) == 1