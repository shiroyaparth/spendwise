from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Budget, Transaction
from app.services.analytics_service import month_bounds

ZERO = Decimal("0")


def calculate_budget_status(amount: Decimal, spent: Decimal) -> dict:
    """
    Pure function (DB nahi chhoota): budget amount aur spent se utilization nikalta hai.
    Status comparison exact Decimal math se hota hai; percent sirf display ke liye round hota hai.
    """
    remaining = amount - spent
    percent = (spent / amount * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

    if spent > amount:
        status = "exceeded"
    elif spent * 5 >= amount * 4:  # spent >= 80% of amount
        status = "warning"
    else:
        status = "ok"

    return {
        "remaining": remaining,
        "percent": percent,
        # Progress bar 100% se zyada nahi bharni chahiye
        "bar_percent": min(percent, Decimal("100")),
        "status": status,
    }


def _expense_totals(user_id: int, first_of_month: date) -> tuple[Decimal, dict[int, Decimal]]:
    """Is user ke ek mahine ka (total expense, {category_id: category expense}), ek hi query mein."""
    start, end = month_bounds(first_of_month)
    statement = (
        db.select(Transaction.category_id, func.sum(Transaction.amount).label("total"))
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end,
        )
        .group_by(Transaction.category_id)
    )
    by_category = {row.category_id: Decimal(row.total) for row in db.session.execute(statement)}
    return sum(by_category.values(), ZERO), by_category


def get_budget_overview(user_id: int, first_of_month: date) -> dict:
    """Is user ke us mahine ke saare budgets, spent/remaining/status ke saath (overall pehle)."""
    statement = (
        db.select(Budget)
        .options(joinedload(Budget.category))
        .where(Budget.user_id == user_id, Budget.month == first_of_month)
    )
    budgets = db.session.scalars(statement).all()
    total_spent, spent_by_category = _expense_totals(user_id, first_of_month)

    items = []
    for budget in budgets:
        is_overall = budget.category_id is None
        spent = total_spent if is_overall else spent_by_category.get(budget.category_id, ZERO)
        item = {
            "id": budget.id,
            "name": "Overall monthly budget" if is_overall else budget.category.name,
            "is_overall": is_overall,
            "amount": budget.amount,
            "spent": spent,
        }
        item.update(calculate_budget_status(budget.amount, spent))
        items.append(item)

    # Overall sabse upar, phir category ke naam se
    items.sort(key=lambda item: (not item["is_overall"], item["name"]))
    return {"items": items, "total_spent": total_spent}


def get_budget_alerts(user_id: int, first_of_month: date) -> list[dict]:
    """Sirf wo budgets jo warning ya exceeded hain."""
    items = get_budget_overview(user_id, first_of_month)["items"]
    return [item for item in items if item["status"] != "ok"]


def save_budget(
    user_id: int, first_of_month: date, category_id: int | None, amount: Decimal
) -> bool:
    """
    Upsert (user ke scope mein): budget hai toh amount update, nahi hai toh insert.
    True return karta hai agar naya banaya. Commit yahan hota hai, error route handle karta hai.
    """
    statement = db.select(Budget).where(
        Budget.user_id == user_id, Budget.month == first_of_month
    )
    if category_id is None:
        statement = statement.where(Budget.category_id.is_(None))
    else:
        statement = statement.where(Budget.category_id == category_id)

    budget = db.session.scalar(statement)
    created = budget is None
    if created:
        db.session.add(
            Budget(user_id=user_id, month=first_of_month, category_id=category_id, amount=amount)
        )
    else:
        budget.amount = amount

    db.session.commit()
    return created