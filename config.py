import os
from urllib.parse import quote_plus

from dotenv import load_dotenv

# .env file ko read karke environment variables mein load karta hai
load_dotenv()


def build_database_uri() -> str:
    """Environment variables se PostgreSQL connection string banata hai."""
    user = os.getenv("DB_USER", "postgres")
    # quote_plus: password mein @, #, / jaise special characters ho toh URL safe bana deta hai
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "spendwise_db")

    # "postgresql+psycopg" batata hai SQLAlchemy ko ki Psycopg 3 driver use karna hai
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-key")
    SQLALCHEMY_DATABASE_URI = build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False