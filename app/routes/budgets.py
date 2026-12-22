from datetime import date

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.forms import BudgetForm
from app.models import Budget
from app.ownership import get_owned_or_404
from app.services.analytics_service import month_bounds, parse_month
from app.services.budget_service import get_budget_overview, save_budget

budgets_bp = Blueprint("budgets", __name__)


def _current_month() -> date:
    return date.today().replace(day=1)


@budgets_bp.route("/", methods=["GET", "POST"])
def index():
    """Budgets list (GET) aur budget set/update (POST). Success par PRG redirect."""
    form = BudgetForm()

    if form.validate_on_submit():
        month = parse_month(form.month.data)
        category_id = form.category_id.data or None  # 0 -> None (overall budget)
        try:
            created = save_budget(current_user.id, month, category_id, form.amount.data)
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Failed to save budget")
            flash("Could not save the budget. Please try again.", "danger")
        else:
            flash("Budget created." if created else "Budget updated.", "success")
            return redirect(url_for("budgets.index", month=month.strftime("%Y-%m")))

    if request.method == "POST":
        # Validation fail: wahi month dikhao jo user ne form mein chuna tha
        month = parse_month(form.month.data) or _current_month()
    else:
        month = parse_month(request.args.get("month")) or _current_month()
        form.month.data = month.strftime("%Y-%m")  # form ka month input prefill

    previous_month = (month.replace(day=1) - month_bounds(month)[0].resolution).replace(day=1)
    next_month = month_bounds(month)[1]

    return render_template(
        "budgets.html",
        form=form,
        overview=get_budget_overview(current_user.id, month),
        month=month,
        month_label=month.strftime("%B %Y"),
        previous_month=previous_month.strftime("%Y-%m"),
        next_month=next_month.strftime("%Y-%m"),
    )


@budgets_bp.route("/<int:budget_id>/delete", methods=["POST"])
def delete(budget_id):
    budget = get_owned_or_404(Budget, budget_id, current_user.id)
    month_param = budget.month.strftime("%Y-%m")
    try:
        db.session.delete(budget)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Failed to delete budget %s", budget_id)
        flash("Could not delete the budget. Please try again.", "danger")
    else:
        flash("Budget deleted.", "success")
    return redirect(url_for("budgets.index", month=month_param))