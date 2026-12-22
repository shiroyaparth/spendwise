from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import case, func
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Category, Transaction

VALID_PERIODS = ("all", "month")
DEFAULT_PERIOD = "all"
RECENT_TRANSACTIONS_LIMIT = 5


def normalize_period(value: str | None) -> str:
    """User se aayi period value ko whitelist se check karta hai."""
    return value if value in VALID_PERIODS else DEFAULT_PERIOD


def get_date_range(period: str, today: date | None = None) -> tuple[date | None, date | None]:
    """
    Period ko (start, end) dates mein badalta hai. End EXCLUSIVE hota hai.
    "all" ke liye (None, None) milta hai, yaani koi date filter nahi.
    """
    if period != "month":
        return None, None

    today = today or date.today()
    start = today.replace(day=1)
    if start.month == 12:
        end = date(start.year + 1, 1, 1)
    else:
        end = date(start.year, start.month + 1, 1)
    return start, end


def _apply_date_range(statement, start: date | None, end: date | None):
    """Query mein date filter jodta hai (agar start/end diye gaye hon)."""
    if start is not None:
        statement = statement.where(Transaction.transaction_date >= start)
    if end is not None:
        statement = statement.where(Transaction.transaction_date < end)
    return statement


def get_totals(
    user_id: int, start: date | None = None, end: date | None = None
) -> tuple[Decimal, Decimal]:
    """Is user ke (total_income, total_expense) ek hi SQL query mein."""
    income_sum = func.coalesce(
        func.sum(case((Transaction.type == "income", Transaction.amount), else_=0)), 0
    )
    expense_sum = func.coalesce(
        func.sum(case((Transaction.type == "expense", Transaction.amount), else_=0)), 0
    )

    statement = _apply_date_range(
        db.select(income_sum, expense_sum).where(Transaction.user_id == user_id), start, end
    )
    total_income, total_expense = db.session.execute(statement).one()
    return Decimal(total_income), Decimal(total_expense)


def calculate_balance(total_income: Decimal, total_expense: Decimal) -> Decimal:
    return total_income - total_expense


def calculate_savings_percentage(total_income: Decimal, total_expense: Decimal) -> Decimal | None:
    """
    (income - expense) / income * 100, 1 decimal place tak.
    Income 0 ho toh percentage define nahi hota, isliye None.
    """
    if total_income <= 0:
        return None
    percentage = (total_income - total_expense) / total_income * 100
    return percentage.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def get_highest_spending_category(
    user_id: int, start: date | None = None, end: date | None = None
) -> dict | None:
    """Is user ki sabse zyada kharch wali category: {"name": ..., "total": ...} ya None."""
    category_total = func.sum(Transaction.amount)

    statement = (
        db.select(Category.name, category_total.label("total"))
        .join(Transaction, Transaction.category_id == Category.id)
        .where(Transaction.user_id == user_id, Transaction.type == "expense")
        .group_by(Category.id, Category.name)
        .order_by(category_total.desc(), Category.name)  # tie ho toh naam se order
    )
    statement = _apply_date_range(statement, start, end).limit(1)

    row = db.session.execute(statement).first()
    if row is None:
        return None
    return {"name": row.name, "total": Decimal(row.total)}


def get_recent_transactions(
    user_id: int, limit: int = RECENT_TRANSACTIONS_LIMIT
) -> list[Transaction]:
    """Is user ki latest transactions (period se independent)."""
    statement = (
        db.select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
        .limit(limit)
    )
    return list(db.session.scalars(statement).all())


def get_dashboard_summary(user_id: int, period: str = DEFAULT_PERIOD) -> dict:
    """Dashboard ke liye saara data ek dictionary mein."""
    start, end = get_date_range(period)

    total_income, total_expense = get_totals(user_id, start, end)

    return {
        "total_income": total_income,
        "total_expense": total_expense,
        "balance": calculate_balance(total_income, total_expense),
        "savings_percentage": calculate_savings_percentage(total_income, total_expense),
        "highest_category": get_highest_spending_category(user_id, start, end),
        "recent_transactions": get_recent_transactions(user_id),
    }