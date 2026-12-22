from datetime import date

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.forms import TransactionForm
from app.models import Transaction
from app.ownership import get_owned_or_404
from app.services.transaction_service import (
    generate_csv,
    get_all_categories,
    get_filtered_totals,
    get_filtered_transactions,
    parse_filters,
)

transactions_bp = Blueprint("transactions", __name__)


@transactions_bp.app_template_filter("inr")
def format_inr(value):
    """Template filter: {{ amount | inr }} -> ₹1,250.50"""
    return f"₹{value:,.2f}"


@transactions_bp.route("/")
def index():
    """Is user ki transactions list: search + filters (query string se)."""
    filters = parse_filters(request.args)
    transactions = get_filtered_transactions(current_user.id, filters)
    total_income, total_expense = get_filtered_totals(current_user.id, filters)

    return render_template(
        "transactions.html",
        transactions=transactions,
        filters=filters,
        categories=get_all_categories(),
        total_income=total_income,
        total_expense=total_expense,
        export_args=filters.to_query_args(),
    )


@transactions_bp.route("/export")
def export():
    """Same filters ke saath CSV download (sirf apna data)."""
    filters = parse_filters(request.args)
    transactions = get_filtered_transactions(current_user.id, filters)

    filename = f"spendwise_transactions_{date.today().isoformat()}.csv"
    return Response(
        generate_csv(transactions),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@transactions_bp.route("/add", methods=["GET", "POST"])
def add():
    form = TransactionForm()

    if form.validate_on_submit():
        transaction = Transaction(
            user_id=current_user.id,  # owner hamesha server decide karta hai, form se kabhi nahi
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
    transaction = get_owned_or_404(Transaction, transaction_id, current_user.id)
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
    transaction = get_owned_or_404(Transaction, transaction_id, current_user.id)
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