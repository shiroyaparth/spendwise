from flask import Blueprint, current_app, flash, redirect, render_template, url_for
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.forms import TransactionForm
from app.models import Transaction

transactions_bp = Blueprint("transactions", __name__)


@transactions_bp.app_template_filter("inr")
def format_inr(value):
    """Template filter: {{ amount | inr }} -> ₹1,250.50"""
    return f"₹{value:,.2f}"


@transactions_bp.route("/")
def index():
    """Saari transactions, latest pehle."""
    statement = (
        db.select(Transaction)
        .options(joinedload(Transaction.category))  # N+1 queries se bachata hai
        .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
    )
    transactions = db.session.scalars(statement).all()
    return render_template("transactions.html", transactions=transactions)


@transactions_bp.route("/add", methods=["GET", "POST"])
def add():
    form = TransactionForm()

    if form.validate_on_submit():
        transaction = Transaction(
            title=form.title.data,
            amount=form.amount.data,
            type=form.type.data,
            category_id=form.category_id.data,
            description=form.description.data or None,
            transaction_date=form.transaction_date.data,
        )
        try:
            db.session.add(transaction)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Failed to add transaction")
            flash("Could not save the transaction. Please try again.", "danger")
        else:
            flash("Transaction added successfully.", "success")
            return redirect(url_for("transactions.index"))

    # GET request, validation failure, ya DB error: form dobara render hota hai
    return render_template("add_transaction.html", form=form)


@transactions_bp.route("/<int:transaction_id>/edit", methods=["GET", "POST"])
def edit(transaction_id):
    transaction = db.get_or_404(Transaction, transaction_id)
    # obj=transaction: GET pe form existing values se prefill hota hai
    form = TransactionForm(obj=transaction)

    if form.validate_on_submit():
        transaction.title = form.title.data
        transaction.amount = form.amount.data
        transaction.type = form.type.data
        transaction.category_id = form.category_id.data
        transaction.description = form.description.data or None
        transaction.transaction_date = form.transaction_date.data
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Failed to update transaction %s", transaction_id)
            flash("Could not update the transaction. Please try again.", "danger")
        else:
            flash("Transaction updated successfully.", "success")
            return redirect(url_for("transactions.index"))

    return render_template("edit_transaction.html", form=form)


@transactions_bp.route("/<int:transaction_id>/delete", methods=["POST"])
def delete(transaction_id):
    transaction = db.get_or_404(Transaction, transaction_id)
    try:
        db.session.delete(transaction)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Failed to delete transaction %s", transaction_id)
        flash("Could not delete the transaction. Please try again.", "danger")
    else:
        flash("Transaction deleted.", "success")
    return redirect(url_for("transactions.index"))