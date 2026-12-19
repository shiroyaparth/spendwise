from flask import Blueprint, render_template

transactions_bp = Blueprint("transactions", __name__)


@transactions_bp.route("/")
def index():
    """Placeholder. Real transaction list Phase 4 mein banegi."""
    return render_template(
        "placeholder.html",
        title="Transactions",
        message="Transaction management Phase 4 mein banega.",
    )