from flask import Blueprint, render_template

budgets_bp = Blueprint("budgets", __name__)


@budgets_bp.route("/")
def index():
    """Placeholder. Budget management Phase 7 mein banega."""
    return render_template(
        "placeholder.html",
        title="Budgets",
        message="Budget management Phase 7 mein banega.",
    )