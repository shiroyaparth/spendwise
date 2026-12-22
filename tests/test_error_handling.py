import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import create_app
from app.models import Budget, Transaction
from config import TestingConfig

SECRET_DETAIL = "secret-db-detail"


@pytest.fixture
def break_commit(monkeypatch):
    """
    Function return karta hai. Usse call karte hi har commit() par database error aane lagta hai.
    Test pehle apna data normal tarah se bana sakta hai, aur route call karne se theek pehle
    break_commit() chalata hai. monkeypatch.undo() se commit wapas normal.
    """

    def _fail(self):
        raise OperationalError("INSERT INTO ...", {}, Exception(SECRET_DETAIL))

    def _activate():
        monkeypatch.setattr(Session, "commit", _fail)
        return monkeypatch

    return _activate


def test_add_survives_database_error(client, expense_form, count_rows, break_commit):
    patch = break_commit()
    response = client.post("/transactions/add", data=expense_form)
    body = response.get_data(as_text=True)

    assert response.status_code == 200  # form wapas aaya, crash nahi
    assert "Could not save the transaction" in body
    assert SECRET_DETAIL not in body  # internal error user ko nahi dikha
    assert 'value="Lunch"' in body  # user ka data bacha raha

    patch.undo()
    assert count_rows(Transaction) == 0


def test_edit_survives_database_error(client, add_transaction, expense_form, break_commit):
    transaction_id = add_transaction()  # normal commit, abhi patch nahi laga
    break_commit()
    response = client.post(f"/transactions/{transaction_id}/edit", data=expense_form)
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Could not update the transaction" in body
    assert SECRET_DETAIL not in body


def test_delete_survives_database_error(client, add_transaction, count_rows, break_commit):
    transaction_id = add_transaction()
    patch = break_commit()
    response = client.post(f"/transactions/{transaction_id}/delete", follow_redirects=True)
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Could not delete the transaction" in body
    assert SECRET_DETAIL not in body

    patch.undo()
    assert count_rows(Transaction) == 1  # delete rollback hua, row bachi hai


def test_budget_save_survives_database_error(client, count_rows, break_commit):
    data = {"month": "2026-12", "category_id": "0", "amount": "5000"}
    patch = break_commit()
    response = client.post("/budgets/", data=data)
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Could not save the budget" in body
    assert SECRET_DETAIL not in body

    patch.undo()
    assert count_rows(Budget) == 0


def test_post_without_csrf_token_is_rejected():
    """Alag app, CSRF protection ON ke saath."""

    class CsrfEnabledConfig(TestingConfig):
        WTF_CSRF_ENABLED = True

    csrf_app = create_app(CsrfEnabledConfig)
    response = csrf_app.test_client().post("/transactions/1/delete")

    assert response.status_code == 400
    assert "Form expired" in response.get_data(as_text=True)