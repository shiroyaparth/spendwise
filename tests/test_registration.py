from urllib.parse import urlparse

import pytest
from werkzeug.security import check_password_hash

from app import create_app
from app.extensions import db, limiter
from app.models import User
from config import TestingConfig

NEW_PASSWORD = "a-brand-new-password"


def register_data(**overrides) -> dict:
    data = {"username": "newuser", "password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD}
    data.update(overrides)
    return data


@pytest.fixture
def rate_limiting_on(monkeypatch):
    monkeypatch.setattr(limiter, "enabled", True)
    limiter.reset()
    yield
    limiter.reset()


def test_register_page_is_public_and_linked_from_login(anonymous_client):
    page = anonymous_client.get("/register")
    assert page.status_code == 200
    assert "Create your account" in page.get_data(as_text=True)
    assert "Create an account" in anonymous_client.get("/login").get_data(as_text=True)


def test_register_creates_account_and_logs_in(app, anonymous_client, count_rows):
    response = anonymous_client.post("/register", data=register_data())

    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/"
    assert count_rows(User) == 1
    assert anonymous_client.get("/").status_code == 200  # seedha logged in

    with app.app_context():
        user = db.session.scalar(db.select(User))
        assert user.username == "newuser"
        assert user.password_hash != NEW_PASSWORD
        assert check_password_hash(user.password_hash, NEW_PASSWORD)


def test_new_user_starts_with_empty_dashboard(anonymous_client):
    anonymous_client.post("/register", data=register_data())
    body = anonymous_client.get("/").get_data(as_text=True)
    assert "No transactions yet" in body
    assert "₹0.00" in body


def test_username_is_normalized(app, anonymous_client):
    anonymous_client.post("/register", data=register_data(username="  NewUser "))
    with app.app_context():
        assert db.session.scalar(db.select(User)).username == "newuser"


def test_duplicate_username_is_rejected_case_insensitively(
    anonymous_client, existing_user, count_rows
):
    response = anonymous_client.post("/register", data=register_data(username="TESTER"))

    assert response.status_code == 200
    assert "That username is already taken." in response.get_data(as_text=True)
    assert count_rows(User) == 1


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"confirm_password": "different-password"}, "Passwords do not match."),
        ({"password": "short", "confirm_password": "short"}, "at least 10"),
        ({"username": "bad name!"}, "can only contain"),
        ({"username": ""}, "Username is required."),
        ({"password": "", "confirm_password": ""}, "Password is required."),
        ({"confirm_password": ""}, "Please confirm your password."),
    ],
)
def test_invalid_registration_is_rejected(anonymous_client, count_rows, overrides, message):
    response = anonymous_client.post("/register", data=register_data(**overrides))

    assert response.status_code == 200
    assert message in response.get_data(as_text=True)
    assert count_rows(User) == 0


def test_logged_in_user_is_redirected_away_from_register(client):
    response = client.get("/register")
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/"


def test_registration_can_be_disabled(app):
    class ClosedConfig(TestingConfig):
        REGISTRATION_ENABLED = False

    closed = create_app(ClosedConfig).test_client()

    assert closed.get("/register").status_code == 404
    assert closed.post("/register", data=register_data()).status_code == 404
    assert "Create an account" not in closed.get("/login").get_data(as_text=True)


def test_registration_is_rate_limited(anonymous_client, count_rows, rate_limiting_on):
    bad = register_data(password="x", confirm_password="x")
    for _ in range(10):
        assert anonymous_client.post("/register", data=bad).status_code == 200

    blocked = anonymous_client.post("/register", data=register_data())
    assert blocked.status_code == 429
    assert count_rows(User) == 0