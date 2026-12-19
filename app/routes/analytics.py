from flask import Blueprint, render_template

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/")
def index():
    """Placeholder. Charts Phase 6 mein banenge."""
    return render_template(
        "placeholder.html",
        title="Analytics",
        message="Chart.js analytics Phase 6 mein banenge.",
    )