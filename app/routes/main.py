from flask import Blueprint, current_app, render_template, request
from sqlalchemy import text

from app.extensions import db
from app.services.dashboard_service import get_dashboard_summary, normalize_period

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def dashboard():
    """Dashboard: route sirf input padhta hai, service ko call karta hai, template render karta hai."""
    period = normalize_period(request.args.get("period"))
    summary = get_dashboard_summary(period)
    return render_template("dashboard.html", summary=summary, period=period)


@main_bp.route("/db-check")
def db_check():
    """Phase 1 ka database connectivity check."""
    try:
        version = db.session.execute(text("SELECT version();")).scalar()
        return f"<h1>Database connected</h1><p>{version}</p>"
    except Exception as error:
        current_app.logger.error("Database connection failed: %s", error)
        return "<h1>Database connection failed</h1><p>Terminal logs check karo.</p>", 500