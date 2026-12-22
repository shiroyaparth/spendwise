from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func
from sqlalchemy.engine import make_url
from werkzeug.security import generate_password_hash

from app import create_app
from app.commands import seed_default_categories
from app.extensions import db
from app.models import Budget, Category, Transaction, User
from config import TestingConfig

TEST_USERNAME = "tester"
OTHER_USERNAME = "other"
TEST_PASSWORD = "correct-horse-battery"
# Tests mein fast hash (sirf test ke liye): har test mein scrypt ka kharcha na ho
TEST_PASSWORD_HASH = generate_password_hash(TEST_PASSWORD, method="pbkdf2:sha256:1000")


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
    """Har test ke baad transactions, budgets aur users saaf (categories seed ki hui rehti hain)."""
    yield
    with app.app_context():
        db.session.rollback()
        db.session.execute(db.delete(Budget))
        db.session.execute(db.delete(Transaction))
        db.session.execute(db.delete(User))
        db.session.commit()


def _create_user(app, username: str) -> int:
    with app.app_context():
        user = User(username=username, password_hash=TEST_PASSWORD_HASH)
        db.session.add(user)
        db.session.commit()
        return user.id


@pytest.fixture
def credentials() -> dict:
    return {"username": TEST_USERNAME, "password": TEST_PASSWORD}


@pytest.fixture
def existing_user(app) -> int:
    """Database mein pehla test user. Uski id return karta hai."""
    return _create_user(app, TEST_USERNAME)


@pytest.fixture
def other_user(app) -> int:
    """Doosra test user (isolation tests ke liye). Uski id return karta hai."""
    return _create_user(app, OTHER_USERNAME)


@pytest.fixture
def anonymous_client(app):
    """Bina login wala client."""
    return app.test_client()


@pytest.fixture
def client(app, existing_user, credentials):
    """Pehle user ka logged-in client (asli /login flow se)."""
    test_client = app.test_client()
    response = test_client.post("/login", data=credentials)
    assert response.status_code == 302
    return test_client


@pytest.fixture
def other_client(app, other_user):
    """Doosre user ka logged-in client."""
    test_client = app.test_client()
    response = test_client.post(
        "/login", data={"username": OTHER_USERNAME, "password": TEST_PASSWORD}
    )
    assert response.status_code == 302
    return test_client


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
def add_transaction(app, category_id, existing_user):
    """
    Seedha database mein transaction daalta hai (form ke bina). Naye record ki id deta hai.
    owner na do toh pehle test user (existing_user) ki hoti hai.
    """

    def _add(
        title="Test item",
        amount="100.00",
        kind="expense",
        category="Food",
        on=None,
        description=None,
        owner=None,
    ) -> int:
        with app.app_context():
            transaction = Transaction(
                user_id=owner or existing_user,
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