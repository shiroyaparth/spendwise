
import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import create_app
from app.extensions import limiter
from config import (
    INSECURE_DEFAULT_SECRET_KEY,
    DevelopmentConfig,
    ProductionConfig,
    TestingConfig,
    get_config,
    normalize_database_url,
)


class ProductionLikeConfig(TestingConfig):
    """Testing ki settings, par 'production' jaisa: testing=False, debug=False."""

    TESTING = False
    SECRET_KEY = "k" * 40


# ---------- config selection ----------

@pytest.mark.parametrize(
    "value, expected",
    [
        (None, DevelopmentConfig),
        ("development", DevelopmentConfig),
        ("production", ProductionConfig),
        (" Production ", ProductionConfig),
    ],
)
def test_get_config_from_app_env(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("APP_ENV", raising=False)
    else:
        monkeypatch.setenv("APP_ENV", value)
    assert get_config() is expected


@pytest.mark.parametrize("value", ["prod", "staging", ""])
def test_unknown_app_env_is_an_error(monkeypatch, value):
    monkeypatch.setenv("APP_ENV", value)
    with pytest.raises(RuntimeError, match="Unknown APP_ENV"):
        get_config()


@pytest.mark.parametrize(
    "url, expected",
    [
        ("postgres://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
        ("postgresql://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
    ],
)
def test_normalize_database_url(url, expected):
    assert normalize_database_url(url) == expected


def test_production_config_defaults():
    assert ProductionConfig.DEBUG is False
    assert ProductionConfig.SESSION_COOKIE_SECURE is True
    assert ProductionConfig.SESSION_COOKIE_HTTPONLY is True
    assert ProductionConfig.SESSION_COOKIE_SAMESITE == "Lax"


# ---------- SECRET_KEY enforcement ----------

@pytest.mark.parametrize("bad_key", [INSECURE_DEFAULT_SECRET_KEY, "short", ""])
def test_production_refuses_weak_secret_key(app, bad_key):
    class WeakKeyConfig(ProductionLikeConfig):
        SECRET_KEY = bad_key

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(WeakKeyConfig)


def test_production_accepts_strong_secret_key(app):
    assert create_app(ProductionLikeConfig) is not None


def test_testing_mode_allows_short_secret_key(app):
    assert create_app(TestingConfig) is not None


# ---------- cookies, proxy, headers ----------

def test_session_cookie_has_security_flags(app, existing_user, credentials):
    class SecureCookieConfig(TestingConfig):
        SESSION_COOKIE_SECURE = True

    secure_app = create_app(SecureCookieConfig)
    response = secure_app.test_client().post(
        "/login", data=credentials, base_url="https://localhost"
    )

    cookie = " ".join(response.headers.getlist("Set-Cookie"))
    assert "Secure" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_forwarded_proto_is_trusted_only_behind_a_proxy(app):
    class BehindProxyConfig(TestingConfig):
        TRUSTED_PROXY_COUNT = 1

    headers = {"X-Forwarded-Proto": "https"}
    behind = create_app(BehindProxyConfig).test_client().get(
        "/login", headers=headers
    )
    direct = app.test_client().get("/login", headers=headers)

    assert "Strict-Transport-Security" in behind.headers
    assert "Strict-Transport-Security" not in direct.headers


def test_security_headers(anonymous_client):
    response = anonymous_client.get("/login")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert "Strict-Transport-Security" not in response.headers


def test_hsts_only_on_https(anonymous_client):
    response = anonymous_client.get("/login", base_url="https://localhost")
    assert response.headers["Strict-Transport-Security"] == "max-age=31536000"


# ---------- health check ----------

def test_healthz_is_public_and_minimal(anonymous_client):
    response = anonymous_client.get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_healthz_reports_database_failure_without_leaking(anonymous_client, monkeypatch):
    def broken(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("secret-db-detail"))

    monkeypatch.setattr(Session, "execute", broken)
    response = anonymous_client.get("/healthz")

    assert response.status_code == 503
    assert response.get_json() == {"status": "unavailable"}
    assert "secret-db-detail" not in response.get_data(as_text=True)


# ---------- login rate limiting ----------
@pytest.fixture
def rate_limiting_on(app, monkeypatch):
    """Enable rate limiting for selected tests."""

    monkeypatch.setattr(limiter, "enabled", True)
    limiter.reset()

    yield

    limiter.reset()


def test_login_is_blocked_after_five_failures(
    anonymous_client, existing_user, credentials, rate_limiting_on
):
    wrong = {
        "username": credentials["username"],
        "password": "wrong-password",
    }

    for _ in range(5):
        assert anonymous_client.post("/login", data=wrong).status_code == 200

    blocked = anonymous_client.post("/login", data=wrong)
    assert blocked.status_code == 429
    assert "Too many" in blocked.get_data(as_text=True)

    # Lockout ke dauran sahi password bhi nahi chalta
    assert anonymous_client.post("/login", data=credentials).status_code == 429


def test_successful_logins_do_not_use_up_the_limit(
    app, existing_user, credentials, rate_limiting_on
):
    for _ in range(8):
        assert app.test_client().post("/login", data=credentials).status_code == 302


def test_get_login_is_never_limited(anonymous_client, rate_limiting_on):
    for _ in range(10):
        assert anonymous_client.get("/login").status_code == 200
