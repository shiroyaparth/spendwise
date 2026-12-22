from datetime import date
from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import DateField, DecimalField, SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, InputRequired, Length, Optional, ValidationError

from app.extensions import db
from app.models import Category
from app.services.analytics_service import parse_month

# Numeric(12, 2) mein max 10 digits integer part + 2 decimal
MAX_AMOUNT = Decimal("9999999999.99")


def validate_money(form, field):
    """Amount: finite, positive, max limit ke andar, aur max 2 decimal places."""
    amount = field.data
    if amount is None:
        return  # parse error (jaise "abc") WTForms pehle hi report kar chuka hai

    # Decimal("NaN") aur Decimal("Infinity") valid parse ho jate hain, inhe rokna zaroori hai
    if not amount.is_finite():
        raise ValidationError("Enter a valid amount.")
    if amount <= 0:
        raise ValidationError("Amount must be greater than zero.")
    if amount > MAX_AMOUNT:
        raise ValidationError("Amount is too large.")
    if amount.as_tuple().exponent < -2:
        raise ValidationError("Amount can have at most 2 decimal places.")


class TransactionForm(FlaskForm):
    title = StringField(
        "Title",
        filters=[lambda value: value.strip() if value else value],
        validators=[
            DataRequired(message="Title is required."),
            Length(max=120, message="Title can be at most 120 characters."),
        ],
    )
    amount = DecimalField(
        "Amount",
        places=2,
        validators=[InputRequired(message="Amount is required."), validate_money],
    )
    type = SelectField(
        "Type",
        choices=[("expense", "Expense"), ("income", "Income")],
        default="expense",
        validators=[DataRequired(message="Select a transaction type.")],
    )
    # choices __init__ mein database se bharte hain
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    transaction_date = DateField(
        "Date",
        default=date.today,
        validators=[InputRequired(message="Select a valid date.")],
    )
    description = TextAreaField(
        "Description",
        filters=[lambda value: value.strip() if value else value],
        validators=[Optional(), Length(max=500, message="Description can be at most 500 characters.")],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categories = db.session.scalars(
            db.select(Category).order_by(Category.id)
        ).all()
        # Dictionary choices = <optgroup> mein grouped dropdown
        self.category_id.choices = {
            "Expense": [(c.id, c.name) for c in categories if c.type == "expense"],
            "Income": [(c.id, c.name) for c in categories if c.type == "income"],
        }

    def validate_category_id(self, field):
        """Category ka type transaction ke type se match hona chahiye."""
        if field.data is None:
            return
        category = db.session.get(Category, field.data)
        if category is None or category.type != self.type.data:
            raise ValidationError("Selected category does not match the transaction type.")


class BudgetForm(FlaskForm):
    month = StringField("Month", validators=[DataRequired(message="Select a month.")])
    # 0 = overall monthly budget (DB mein category_id NULL), baaki expense categories
    category_id = SelectField("Budget for", coerce=int)
    amount = DecimalField(
        "Budget amount",
        places=2,
        validators=[InputRequired(message="Amount is required."), validate_money],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        expense_categories = db.session.scalars(
            db.select(Category).where(Category.type == "expense").order_by(Category.id)
        ).all()
        self.category_id.choices = [(0, "Overall monthly budget")] + [
            (category.id, category.name) for category in expense_categories
        ]

    def validate_month(self, field):
        if parse_month(field.data) is None:
            raise ValidationError("Enter a valid month.")