from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func
from sqlalchemy.engine import make_url

from app import create_app
from app.commands import seed_default_categories
from app.extensions import db
from app.models import Budget, Category, Transaction
from config import TestingConfig


@pytest.fixture(scope="session")
def app():
    """Poore test session ke liye ek app. Test database naye sire se banta hai."""
    database_name = make_url(TestingConfig.SQLALCHEMY_DATABASE_URI).database
    # Safety guard: galti se dev database par drop_all() na chal jaye
    if not database_name or "test" not in database_name:
        pytest.exit(
            f"Refusing to run tests against database '{database_name}'. "
            "The test database name must contain 'test'.",
            returncode=1,
        )

    app = create_app(TestingConfig)
    with app.app_context():
        db.drop_all()
        db.create_all()
        seed_default_categories()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables(app):
    """Har test ke baad transactions aur budgets saaf (categories seed ki hui rehti hain)."""
    yield
    with app.app_context():
        db.session.rollback()
        db.session.execute(db.delete(Budget))
        db.session.execute(db.delete(Transaction))
        db.session.commit()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def category_id(app):
    """category_id("Food", "expense") -> database ki id."""

    def _category_id(name: str, category_type: str) -> int:
        with app.app_context():
            return db.session.scalar(
                db.select(Category.id).where(
                    Category.name == name, Category.type == category_type
                )
            )

    return _category_id


@pytest.fixture
def add_transaction(app, category_id):
    """Seedha database mein transaction daalta hai (form ke bina). Naye record ki id deta hai."""

    def _add(
        title="Test item",
        amount="100.00",
        kind="expense",
        category="Food",
        on=None,
        description=None,
    ) -> int:
        with app.app_context():
            transaction = Transaction(
                title=title,
                amount=Decimal(amount),
                type=kind,
                category_id=category_id(category, kind),
                transaction_date=on or date.today(),
                description=description,
            )
            db.session.add(transaction)
            db.session.commit()
            return transaction.id

    return _add


@pytest.fixture
def count_rows(app):
    def _count(model) -> int:
        with app.app_context():
            return db.session.scalar(db.select(func.count()).select_from(model))

    return _count


@pytest.fixture
def expense_form(category_id) -> dict:
    """Ek valid expense form ka data. Tests ismein se fields override karte hain."""
    return {
        "title": "Lunch",
        "amount": "250.50",
        "type": "expense",
        "category_id": str(category_id("Food", "expense")),
        "transaction_date": date.today().isoformat(),
        "description": "",
    }