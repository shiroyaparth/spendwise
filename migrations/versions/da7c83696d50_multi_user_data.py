"""multi user data

Revision ID: da7c83696d50
Revises: d9fc98e0ff00
Create Date: 2026-12-22 19:08:09.813514

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'da7c83696d50'
down_revision = 'd9fc98e0ff00'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    # 1. user_id pehle nullable, taaki existing rows par fail na ho
    op.add_column("transactions", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("budgets", sa.Column("user_id", sa.Integer(), nullable=True))

    # 2. Existing data pehle (sabse purane) user ka maana jata hai
    owner_id = bind.execute(sa.text("SELECT id FROM users ORDER BY id LIMIT 1")).scalar()
    if owner_id is not None:
        bind.execute(sa.text("UPDATE transactions SET user_id = :uid"), {"uid": owner_id})
        bind.execute(sa.text("UPDATE budgets SET user_id = :uid"), {"uid": owner_id})
    else:
        leftovers = bind.execute(
            sa.text("SELECT (SELECT count(*) FROM transactions) + (SELECT count(*) FROM budgets)")
        ).scalar()
        if leftovers:
            raise RuntimeError(
                "Transactions or budgets exist but there is no user to own them. "
                "Run 'flask --app run create-user' first, then upgrade again."
            )

    # 3. Ab NOT NULL aur foreign key
    op.alter_column("transactions", "user_id", nullable=False)
    op.alter_column("budgets", "user_id", nullable=False)
    op.create_foreign_key(
        "fk_transactions_user_id_users", "transactions", "users", ["user_id"], ["id"], ondelete="CASCADE"
    )
    op.create_foreign_key(
        "fk_budgets_user_id_users", "budgets", "users", ["user_id"], ["id"], ondelete="CASCADE"
    )

    # 4. Transactions ka index: (user_id, date)
    op.drop_index("ix_transactions_transaction_date", table_name="transactions")
    op.create_index(
        "ix_transactions_user_id_transaction_date", "transactions", ["user_id", "transaction_date"]
    )

    # 5. Budget uniqueness user ke hisaab se
    op.drop_constraint("uq_budgets_month_category_id", "budgets", type_="unique")
    op.drop_index("uq_budgets_overall_month", table_name="budgets")
    op.create_unique_constraint(
        "uq_budgets_user_month_category_id", "budgets", ["user_id", "month", "category_id"]
    )
    op.create_index(
        "uq_budgets_overall_user_month",
        "budgets",
        ["user_id", "month"],
        unique=True,
        postgresql_where=sa.text("category_id IS NULL"),
    )


def downgrade():
    # Dhyan: multi-user data ho toh purane (user-less) unique rules toot sakte hain
    op.drop_index("uq_budgets_overall_user_month", table_name="budgets")
    op.drop_constraint("uq_budgets_user_month_category_id", "budgets", type_="unique")
    op.create_unique_constraint("uq_budgets_month_category_id", "budgets", ["month", "category_id"])
    op.create_index(
        "uq_budgets_overall_month",
        "budgets",
        ["month"],
        unique=True,
        postgresql_where=sa.text("category_id IS NULL"),
    )

    op.drop_index("ix_transactions_user_id_transaction_date", table_name="transactions")
    op.create_index("ix_transactions_transaction_date", "transactions", ["transaction_date"])

    op.drop_constraint("fk_budgets_user_id_users", "budgets", type_="foreignkey")
    op.drop_constraint("fk_transactions_user_id_users", "transactions", type_="foreignkey")
    op.drop_column("budgets", "user_id")
    op.drop_column("transactions", "user_id")
