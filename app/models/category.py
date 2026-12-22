from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.budget import Budget
    from app.models.transaction import Transaction


class Category(db.Model):
    __tablename__ = "categories"
    __table_args__ = (
        # "Other" naam income aur expense dono mein hai, isliye (name, type) unique hai
        UniqueConstraint("name", "type", name="uq_categories_name_type"),
        CheckConstraint("type IN ('income', 'expense')", name="type_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    type: Mapped[str] = mapped_column(String(10))  # "income" ya "expense"

    transactions: Mapped[list[Transaction]] = relationship(back_populates="category")
    budgets: Mapped[list[Budget]] = relationship(back_populates="category")

    def __repr__(self) -> str:
        return f"<Category {self.id} {self.name} ({self.type})>"