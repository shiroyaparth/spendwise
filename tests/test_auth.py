from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import func
from werkzeug.security import check_password_hash

from app.extensions import db
from app.models import Transaction, User
from app.services.auth_service import authenticate, create_user, set_password

PROTECTED_URLS = [
    "/",
    "/transactions/",
    "/transactions/add",
    "/transactions/export",
    "/budgets/",
    "/analytics/",
]

LONG_PASSWORD = "a-long-password-1"


# ---------- default-deny ----------

@pytest.mark.parametrize("url", PROTECTED_URLS)
def test_protected_pages_redirect_to_login(anonymous_client, url):
    response = anonymous_client.get(url)
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/login"


def test_db_check_route_no_longer_exists(client):
    # Version leak rokne ke liye hata diya gaya (ab koi bhi register kar sakta hai)
    assert client.get("/db-check").status_code == 404


def test_redirect_keeps_original_page_in_next(anonymous_client):
    response = anonymous_client.get("/transactions/?type=income")
    query = parse_qs(urlparse(response.headers["Location"]).query)
    assert query["next"] == ["/transactions/?type=income"]


def test_anonymous_post_is_redirected_and_changes_nothing(anonymous_client, add_transaction, count_rows):
    transaction_id = add_transaction()
    response = anonymous_client.post(f"/transactions/{transaction_id}/delete")

    location = urlparse(response.headers["Location"])
    assert response.status_code == 302
    assert location.path == "/login"
    assert location.query == ""  # POST ke liye next nahi
    assert count_rows(Transaction) == 1


def test_chart_data_returns_401_json_when_anonymous(anonymous_client):
    response = anonymous_client.get("/analytics/data/monthly")
    assert response.status_code == 401
    assert response.get_json() == {"error": "Authentication required"}


def test_static_files_and_login_page_are_public(anonymous_client):
    assert anonymous_client.get("/static/css/style.css").status_code == 200
    body_response = anonymous_client.get("/login")
    assert body_response.status_code == 200
    body = body_response.get_data(as_text=True)
    assert "Log in to SpendWise" in body
    assert "Transactions" not in body  # sidebar logged-out user ko nahi dikhta


def test_unknown_url_is_still_404_when_anonymous(anonymous_client):
    assert anonymous_client.get("/no-such-page").status_code == 404


# ---------- login ----------

def test_login_success(anonymous_client, existing_user, credentials):
    response = anonymous_client.post("/login", data=credentials)
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/"
    assert anonymous_client.get("/").status_code == 200


def test_username_is_case_insensitive(anonymous_client, existing_user, credentials):
    response = anonymous_client.post("/login", data={**credentials, "username": "  TESTER "})
    assert response.status_code == 302


@pytest.mark.parametrize(
    "overrides",
    [{"password": "wrong-password"}, {"username": "nobody"}],
)
def test_wrong_credentials_get_same_generic_message(anonymous_client, existing_user, credentials, overrides):
    response = anonymous_client.post("/login", data={**credentials, **overrides})

    assert response.status_code == 200
    assert "Invalid username or password." in response.get_data(as_text=True)
    assert anonymous_client.get("/").status_code == 302  # login nahi hua


def test_empty_login_fields_show_errors(anonymous_client):
    response = anonymous_client.post("/login", data={"username": "", "password": ""})
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Username is required." in body
    assert "Password is required." in body


def test_login_redirects_to_next_page(anonymous_client, existing_user, credentials):
    response = anonymous_client.post("/login?next=/transactions/", data=credentials)
    assert response.headers["Location"] == "/transactions/"


@pytest.mark.parametrize(
    "unsafe_next",
    ["https://evil.com", "//evil.com", "/\\evil.com", "javascript:alert(1)"],
)
def test_unsafe_next_is_ignored(anonymous_client, existing_user, credentials, unsafe_next):
    response = anonymous_client.post("/login", query_string={"next": unsafe_next}, data=credentials)

    location = urlparse(response.headers["Location"])
    assert response.status_code == 302
    assert location.netloc == ""
    assert location.path == "/"


def test_logged_in_user_visiting_login_goes_to_dashboard(client):
    response = client.get("/login")
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/"


def test_logged_in_pages_show_username_and_logout(client):
    body = client.get("/").get_data(as_text=True)
    assert "tester" in body
    assert "Log out" in body


# ---------- logout ----------

def test_logout_ends_session(client):
    response = client.post("/logout")
    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/login"

    assert urlparse(client.get("/transactions/").headers["Location"]).path == "/login"


def test_logout_via_get_is_not_allowed(client):
    assert client.get("/logout").status_code == 405


def test_anonymous_logout_redirects_to_login(anonymous_client):
    response = anonymous_client.post("/logout")
    assert urlparse(response.headers["Location"]).path == "/login"


# ---------- service ----------

def test_password_is_stored_hashed(app):
    with app.app_context():
        user = create_user("Manav", LONG_PASSWORD)
        assert user.username == "manav"  # normalized
        assert user.password_hash != LONG_PASSWORD
        assert LONG_PASSWORD not in user.password_hash
        assert check_password_hash(user.password_hash, LONG_PASSWORD)


@pytest.mark.parametrize(
    "username, password, message",
    [
        ("", LONG_PASSWORD, "Username is required"),
        ("   ", LONG_PASSWORD, "Username is required"),
        ("bad name!", LONG_PASSWORD, "can only contain"),
        ("x" * 51, LONG_PASSWORD, "at most 50"),
        ("manav", "short", "at least 10"),
        ("manav", "p" * 129, "at most 128"),
    ],
)
def test_create_user_validation(app, username, password, message):
    with app.app_context():
        with pytest.raises(ValueError, match=message):
            create_user(username, password)
        assert db.session.scalar(db.select(User)) is None


def test_multiple_users_allowed_but_not_duplicate_usernames(app):
    with app.app_context():
        create_user("manav", LONG_PASSWORD)
        create_user("second", LONG_PASSWORD)
        with pytest.raises(ValueError, match="already taken"):
            create_user("MANAV", LONG_PASSWORD)  # case-insensitive duplicate

        assert db.session.scalar(db.select(func.count()).select_from(User)) == 2


def test_authenticate(app, existing_user, credentials):
    with app.app_context():
        assert authenticate(credentials["username"], credentials["password"]) is not None
        assert authenticate("Tester ", credentials["password"]) is not None
        assert authenticate("tester", "wrong") is None
        assert authenticate("nobody", credentials["password"]) is None
        assert authenticate("", "") is None
        assert authenticate(None, None) is None


def test_set_password_replaces_old_password(app):
    with app.app_context():
        create_user("manav", LONG_PASSWORD)
        set_password("manav", "another-long-pass-2")

        assert authenticate("manav", LONG_PASSWORD) is None
        assert authenticate("manav", "another-long-pass-2") is not None

        with pytest.raises(ValueError, match="No such user"):
            set_password("nobody", "another-long-pass-2")
        with pytest.raises(ValueError, match="at least 10"):
            set_password("manav", "short")


# ---------- CLI ----------

def test_cli_create_user_and_set_password(app):
    runner = app.test_cli_runner()

    result = runner.invoke(args=["create-user", "--username", "Manav", "--password", LONG_PASSWORD])
    assert result.exit_code == 0
    assert "User 'manav' created." in result.output

    duplicate = runner.invoke(args=["create-user", "--username", "MANAV", "--password", LONG_PASSWORD])
    assert duplicate.exit_code != 0
    assert "already taken" in duplicate.output

    changed = runner.invoke(
        args=["set-password", "--username", "manav", "--password", "another-long-pass-2"]
    )
    assert changed.exit_code == 0

    with app.app_context():
        assert authenticate("manav", "another-long-pass-2") is not None
        assert authenticate("manav", LONG_PASSWORD) is None


def test_cli_rejects_weak_password(app):
    result = app.test_cli_runner().invoke(
        args=["create-user", "--username", "manav", "--password", "short"]
    )
    assert result.exit_code != 0
    assert "at least 10" in result.output