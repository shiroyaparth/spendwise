import calendar
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import case, extract, func

from app.extensions import db
from app.models import Category, Transaction

MIN_YEAR = 2000
MAX_YEAR = 2100


def _to_float(value: Decimal | int) -> float:
    """Sirf chart display ke liye. Paise ki calculation kabhi float mein nahi hoti."""
    return float(value)


def _shift_month(first_of_month: date, delta: int) -> date:
    """Mahine ka pehla din, delta mahine aage (+) ya peeche (-)."""
    index = first_of_month.year * 12 + (first_of_month.month - 1) + delta
    return date(index // 12, index % 12 + 1, 1)


def parse_month(value: str | None) -> date | None:
    """
    "2026-12" -> date(2026, 12, 1). Galat/khali/range ke bahar ho toh None.
    User input hai, isliye strictly validate karte hain.
    """
    if not value:
        return None
    try:
        parsed = datetime.strptime(value, "%Y-%m").date()
    except ValueError:
        return None
    if not MIN_YEAR <= parsed.year <= MAX_YEAR:
        return None
    return parsed


def month_bounds(first_of_month: date) -> tuple[date, date]:
    """(start, end) dono dates, end EXCLUSIVE (agle mahine ka pehla din)."""
    return first_of_month, _shift_month(first_of_month, 1)


def get_monthly_summary(user_id: int, months: int = 6, today: date | None = None) -> dict:
    """Is user ke last `months` mahino ki income vs expense, missing months zero se fill."""
    today = today or date.today()
    current_month = today.replace(day=1)
    start = _shift_month(current_month, -(months - 1))
    end = _shift_month(current_month, 1)

    year_col = extract("year", Transaction.transaction_date)
    month_col = extract("month", Transaction.transaction_date)
    income_sum = func.coalesce(
        func.sum(case((Transaction.type == "income", Transaction.amount), else_=0)), 0
    )
    expense_sum = func.coalesce(
        func.sum(case((Transaction.type == "expense", Transaction.amount), else_=0)), 0
    )

    statement = (
        db.select(
            year_col.label("year"),
            month_col.label("month"),
            income_sum.label("income"),
            expense_sum.label("expense"),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end,
        )
        .group_by(year_col, month_col)
    )

    # {(2026, 12): row}: lookup ke liye dictionary
    rows_by_month = {
        (int(row.year), int(row.month)): row for row in db.session.execute(statement)
    }

    labels, income, expense = [], [], []
    for offset in range(months):
        month_start = _shift_month(start, offset)
        row = rows_by_month.get((month_start.year, month_start.month))
        labels.append(month_start.strftime("%b %Y"))
        income.append(_to_float(row.income) if row else 0.0)
        expense.append(_to_float(row.expense) if row else 0.0)

    return {"labels": labels, "income": income, "expense": expense}


def get_category_breakdown(
    user_id: int, start: date | None = None, end: date | None = None
) -> dict:
    """Is user ke category-wise expense totals (bade se chhota). start/end None ho toh all-time."""
    category_total = func.sum(Transaction.amount)

    statement = (
        db.select(Category.name, category_total.label("total"))
        .join(Transaction, Transaction.category_id == Category.id)
        .where(Transaction.user_id == user_id, Transaction.type == "expense")
        .group_by(Category.id, Category.name)
        .order_by(category_total.desc(), Category.name)
    )
    if start is not None:
        statement = statement.where(Transaction.transaction_date >= start)
    if end is not None:
        statement = statement.where(Transaction.transaction_date < end)

    rows = db.session.execute(statement).all()
    return {
        "labels": [row.name for row in rows],
        "values": [_to_float(row.total) for row in rows],
    }


def get_daily_spending(user_id: int, first_of_month: date) -> dict:
    """Is user ke ek mahine ke har din ka total expense (kharch na hua ho toh 0)."""
    start, end = month_bounds(first_of_month)
    day_total = func.sum(Transaction.amount)

    statement = (
        db.select(Transaction.transaction_date, day_total.label("total"))
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end,
        )
        .group_by(Transaction.transaction_date)
    )
    totals_by_date = {row.transaction_date: row.total for row in db.session.execute(statement)}

    days_in_month = calendar.monthrange(first_of_month.year, first_of_month.month)[1]
    labels, values = [], []
    for day in range(1, days_in_month + 1):
        labels.append(str(day))
        values.append(_to_float(totals_by_date.get(first_of_month.replace(day=day), 0)))

    return {
        "labels": labels,
        "values": values,
        "month_label": first_of_month.strftime("%B %Y"),
    }