import os
from urllib.parse import quote_plus

from dotenv import load_dotenv

# .env file ko read karke environment variables mein load karta hai
# (already set environment variables ko override nahi karta)
load_dotenv()

INSECURE_DEFAULT_SECRET_KEY = "dev-only-insecure-key"


def normalize_database_url(url: str) -> str:
    """
    Hosts 'postgres://...' ya 'postgresql://...' dete hain. SQLAlchemy ko driver chahiye,
    isliye Psycopg 3 wala 'postgresql+psycopg://...' banate hain.
    """
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def build_database_uri(database_name: str | None = None) -> str:
    """Environment variables se PostgreSQL connection string banata hai."""
    user = os.getenv("DB_USER", "postgres")
    # quote_plus: password mein @, #, / jaise special characters ho toh URL safe bana deta hai
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = database_name or os.getenv("DB_NAME", "spendwise_db")

    # "postgresql+psycopg" batata hai SQLAlchemy ko ki Psycopg 3 driver use karna hai
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"


def database_uri_from_env() -> str:
    """DATABASE_URL ho toh wahi (hosting platforms), warna alag DB_* variables (local)."""
    url = os.getenv("DATABASE_URL")
    if url:
        return normalize_database_url(url)
    return build_database_uri()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", INSECURE_DEFAULT_SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = database_uri_from_env()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Har connection use se pehle check: managed DB idle connections band kar deta hai
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session cookie: JavaScript se padhi nahi ja sakti, aur doosri sites ke POST ke saath nahi jati
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Kitne reverse proxies ke peeche hain (0 = koi nahi). Galat value se IP spoofing possible hai.
    TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "0"))

    # Flask-Limiter
    RATELIMIT_ENABLED = True
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True
        # "0" karne par /register band ho jata hai (404). Naye users na chahiye toh band rakho.
    REGISTRATION_ENABLED = os.getenv("REGISTRATION_ENABLED", "1").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True  # cookie sirf HTTPS par jayegi
    PREFERRED_URL_SCHEME = "https"
    # Production mein default: 1 proxy (hosting platform ka)
    TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "1"))


class TestingConfig(Config):
    """Tests ke liye: alag database, CSRF aur rate limiting off."""

    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-key"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = True    
    SQLALCHEMY_DATABASE_URI = build_database_uri(
        os.getenv("DB_TEST_NAME", "spendwise_test_db")
    )


def get_config():
    """APP_ENV se config class chunta hai. Typo par error, taaki galti se dev mode live na jaye."""
    environment = os.getenv("APP_ENV", "development").strip().lower()
    if environment == "development":
        return DevelopmentConfig
    if environment == "production":
        return ProductionConfig
    raise RuntimeError(
        f"Unknown APP_ENV '{environment}'. Use 'development' or 'production'."
    )