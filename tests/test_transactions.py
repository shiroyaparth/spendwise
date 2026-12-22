from datetime import timedelta
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import Transaction


def test_add_expense_saves_to_database(app, client, expense_form, count_rows):
    response = client.post("/transactions/add", data=expense_form)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/transactions/")
    assert count_rows(Transaction) == 1

    with app.app_context():
        transaction = db.session.scalar(db.select(Transaction))
        assert transaction.title == "Lunch"
        assert transaction.amount == Decimal("250.50")
        assert transaction.type == "expense"
        assert transaction.description is None  # khali description NULL store hoti hai


def test_add_shows_success_flash(client, expense_form):
    response = client.post("/transactions/add", data=expense_form, follow_redirects=True)
    assert "Transaction added successfully." in response.get_data(as_text=True)


def test_add_income(client, expense_form, category_id, count_rows):
    expense_form.update(type="income", category_id=str(category_id("Salary", "income")))
    assert client.post("/transactions/add", data=expense_form).status_code == 302
    assert count_rows(Transaction) == 1


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"title": "   "}, "Title is required."),
        ({"title": "x" * 121}, "Title can be at most 120 characters."),
        ({"amount": ""}, "Amount is required."),
        ({"amount": "0"}, "Amount must be greater than zero."),
        ({"amount": "-5"}, "Amount must be greater than zero."),
        ({"amount": "10.555"}, "Amount can have at most 2 decimal places."),
        ({"amount": "99999999999"}, "Amount is too large."),
        ({"amount": "NaN"}, "Enter a valid amount."),
        ({"amount": "Infinity"}, "Enter a valid amount."),
        ({"amount": "abc"}, None),
        ({"transaction_date": ""}, "Select a valid date."),
        ({"transaction_date": "not-a-date"}, None),
        ({"type": "gift"}, "Not a valid choice."),
    ],
)
def test_invalid_input_is_rejected(client, expense_form, count_rows, overrides, message):
    response = client.post("/transactions/add", data={**expense_form, **overrides})

    # Redirect nahi hua: form dobara render hua, errors ke saath
    assert response.status_code == 200
    if message:
        assert message in response.get_data(as_text=True)
    assert count_rows(Transaction) == 0


def test_category_must_match_transaction_type(client, expense_form, category_id, count_rows):
    expense_form["category_id"] = str(category_id("Salary", "income"))  # expense + income category
    response = client.post("/transactions/add", data=expense_form)

    assert response.status_code == 200
    assert "Selected category does not match the transaction type." in response.get_data(as_text=True)
    assert count_rows(Transaction) == 0


def test_unknown_category_is_rejected(client, expense_form, count_rows):
    expense_form["category_id"] = "9999"
    response = client.post("/transactions/add", data=expense_form)
    assert response.status_code == 200
    assert count_rows(Transaction) == 0


def test_edit_form_is_prefilled(client, add_transaction):
    transaction_id = add_transaction(title="Prefill check")
    response = client.get(f"/transactions/{transaction_id}/edit")
    assert response.status_code == 200
    assert 'value="Prefill check"' in response.get_data(as_text=True)


def test_edit_updates_transaction(app, client, add_transaction, expense_form):
    transaction_id = add_transaction(title="Old title", amount="100.00")
    expense_form.update(title="New title", amount="175.25")

    response = client.post(f"/transactions/{transaction_id}/edit", data=expense_form)
    assert response.status_code == 302

    with app.app_context():
        transaction = db.session.get(Transaction, transaction_id)
        assert transaction.title == "New title"
        assert transaction.amount == Decimal("175.25")
        # updated_at ka onupdate trigger hua
        assert transaction.updated_at > transaction.created_at


def test_invalid_edit_does_not_change_row(app, client, add_transaction, expense_form):
    transaction_id = add_transaction(title="Keep me", amount="100.00")
    expense_form["amount"] = "-1"

    response = client.post(f"/transactions/{transaction_id}/edit", data=expense_form)
    assert response.status_code == 200

    with app.app_context():
        transaction = db.session.get(Transaction, transaction_id)
        assert transaction.title == "Keep me"
        assert transaction.amount == Decimal("100.00")


def test_edit_missing_transaction_returns_404(client, expense_form):
    assert client.post("/transactions/9999/edit", data=expense_form).status_code == 404


def test_delete_removes_transaction(client, add_transaction, count_rows):
    transaction_id = add_transaction()
    response = client.post(f"/transactions/{transaction_id}/delete", follow_redirects=True)

    assert response.status_code == 200
    assert "Transaction deleted." in response.get_data(as_text=True)
    assert count_rows(Transaction) == 0


def test_delete_missing_transaction_returns_404(client):
    assert client.post("/transactions/9999/delete").status_code == 404


def test_list_shows_newest_first(client, add_transaction):
    from datetime import date

    older = date.today() - timedelta(days=5)
    add_transaction(title="Older entry", on=older)
    add_transaction(title="Newer entry")

    body = client.get("/transactions/").get_data(as_text=True)
    assert body.index("Newer entry") < body.index("Older entry")