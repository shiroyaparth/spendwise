from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.category import Category


class Budget(db.Model):
    """
    Har budget ek user ka hota hai.
    category_id NULL     -> us user ka us month ka overall spending budget
    category_id NOT NULL -> us user ka us month ka category-specific budget
    month hamesha mahine ka pehla din hota hai (jaise 2026-12-01).
    """

    __tablename__ = "budgets"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("EXTRACT(DAY FROM month) = 1", name="month_first_day"),
        # Ek user ke ek month mein ek category ka sirf ek budget
        UniqueConstraint(
            "user_id", "month", "category_id", name="uq_budgets_user_month_category_id"
        ),
        # NULL category (overall budget) ke liye partial unique index: PostgreSQL
        # unique constraint mein NULLs ko distinct maanta hai
        Index(
            "uq_budgets_overall_user_month",
            "user_id",
            "month",
            unique=True,
            postgresql_where=text("category_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    month: Mapped[date] = mapped_column(Date)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    category: Mapped[Category | None] = relationship(back_populates="budgets")

    def __repr__(self) -> str:
        scope = self.category_id if self.category_id else "overall"
        return f"<Budget user={self.user_id} {self.month} {scope} {self.amount}>"