import csv
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterator, Mapping

from sqlalchemy import case, func
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Category, Transaction

VALID_TYPES = ("income", "expense")
MAX_SEARCH_LENGTH = 100
CSV_HEADERS = ["Date", "Title", "Type", "Category", "Amount", "Description"]
# Excel in characters se shuru hone wale cells ko formula samajhta hai
CSV_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True)
class TransactionFilters:
    """Validated filters. Khali/None ka matlab: ye filter lagao mat."""

    q: str = ""
    type: str = ""
    category_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None

    @property
    def is_active(self) -> bool:
        return bool(
            self.q or self.type or self.category_id or self.start_date or self.end_date
        )

    def to_query_args(self) -> dict:
        """Sirf active filters, url_for(...) ko dene ke liye (export link ke kaam aata hai)."""
        args = {
            "q": self.q or None,
            "type": self.type or None,
            "category_id": self.category_id,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
        }
        return {key: value for key, value in args.items() if value is not None}


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def parse_filters(args: Mapping[str, str]) -> TransactionFilters:
    """request.args se filters nikalta hai. Galat values ignore hoti hain, error nahi aata."""
    q = (args.get("q") or "").strip()[:MAX_SEARCH_LENGTH]

    transaction_type = args.get("type", "")
    if transaction_type not in VALID_TYPES:
        transaction_type = ""

    try:
        category_id = int(args.get("category_id", ""))
    except ValueError:
        category_id = None
    if category_id is not None and category_id <= 0:
        category_id = None

    start_date = _parse_date(args.get("start_date"))
    end_date = _parse_date(args.get("end_date"))
    if start_date and end_date and start_date > end_date:
        start_date, end_date = end_date, start_date

    return TransactionFilters(
        q=q,
        type=transaction_type,
        category_id=category_id,
        start_date=start_date,
        end_date=end_date,
    )


def _escape_like(value: str) -> str:
    """LIKE ke special characters (\\, %, _) ko literal bana deta hai."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_conditions(user_id: int, filters: TransactionFilters) -> list:
    """
    SQL conditions. Pehli condition HAMESHA user ki hai: list, totals aur CSV teeno yahi
    use karte hain, isliye koi bhi query doosre user ka data nahi laa sakti.
    """
    conditions = [Transaction.user_id == user_id]
    if filters.q:
        pattern = f"%{_escape_like(filters.q)}%"
        conditions.append(Transaction.title.ilike(pattern, escape="\\"))
    if filters.type:
        conditions.append(Transaction.type == filters.type)
    if filters.category_id is not None:
        conditions.append(Transaction.category_id == filters.category_id)
    if filters.start_date is not None:
        conditions.append(Transaction.transaction_date >= filters.start_date)
    if filters.end_date is not None:
        conditions.append(Transaction.transaction_date <= filters.end_date)
    return conditions


def get_filtered_transactions(user_id: int, filters: TransactionFilters) -> list[Transaction]:
    statement = (
        db.select(Transaction)
        .options(joinedload(Transaction.category))
        .where(*build_conditions(user_id, filters))
        .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
    )
    return list(db.session.scalars(statement).all())


def get_filtered_totals(user_id: int, filters: TransactionFilters) -> tuple[Decimal, Decimal]:
    """Filtered rows ka (total_income, total_expense), ek hi aggregate query mein."""
    income_sum = func.coalesce(
        func.sum(case((Transaction.type == "income", Transaction.amount), else_=0)), 0
    )
    expense_sum = func.coalesce(
        func.sum(case((Transaction.type == "expense", Transaction.amount), else_=0)), 0
    )
    statement = db.select(income_sum, expense_sum).where(*build_conditions(user_id, filters))
    total_income, total_expense = db.session.execute(statement).one()
    return Decimal(total_income), Decimal(total_expense)


def get_all_categories() -> list[Category]:
    """Filter dropdown ke liye (categories sab users ke liye shared hain)."""
    return list(db.session.scalars(db.select(Category).order_by(Category.id)).all())


def _safe_cell(value: str | None) -> str:
    """Formula-looking text ke aage ' laga deta hai (CSV injection se bachav)."""
    text = value or ""
    if text.startswith(CSV_DANGEROUS_PREFIXES):
        return "'" + text
    return text


def generate_csv(transactions: list[Transaction]) -> Iterator[str]:
    """CSV ko chunks (row-by-row) mein yield karta hai."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    def flush() -> str:
        chunk = buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        return chunk

    yield "\ufeff"  # UTF-8 BOM: Excel ke liye
    writer.writerow(CSV_HEADERS)
    yield flush()

    for transaction in transactions:
        writer.writerow(
            [
                transaction.transaction_date.isoformat(),
                _safe_cell(transaction.title),
                transaction.type,
                _safe_cell(transaction.category.name),
                f"{transaction.amount:.2f}",
                _safe_cell(transaction.description),
            ]
        )
        yield flush()