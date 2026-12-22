from datetime import date

from flask import Blueprint, current_app, jsonify, render_template, request, url_for
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.services.budget_service import get_budget_alerts
from app.services.dashboard_service import get_dashboard_summary, normalize_period

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def dashboard():
    """Dashboard: route sirf input padhta hai, service ko call karta hai, template render karta hai."""
    period = normalize_period(request.args.get("period"))
    summary = get_dashboard_summary(period)

    # Doughnut chart ka data URL: "month" period mein current month, warna all-time.
    # url_for None wale parameters ko URL se hata deta hai.
    chart_month = date.today().strftime("%Y-%m") if period == "month" else None
    category_chart_url = url_for("analytics.category_data", month=chart_month)

    # Budget alerts hamesha current month ke hote hain (period toggle se independent)
    budget_alerts = get_budget_alerts(date.today().replace(day=1))

    return render_template(
        "dashboard.html",
        summary=summary,
        period=period,
        category_chart_url=category_chart_url,
        budget_alerts=budget_alerts,
    )


@main_bp.route("/healthz")
def healthz():
    """Public health check (hosting platform ke liye). DB chal raha hai ya nahi, bas itna batata hai."""
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        current_app.logger.exception("Health check failed")
        return jsonify(status="unavailable"), 503
    return jsonify(status="ok")


@main_bp.route("/db-check")
def db_check():
    """Phase 1 ka database connectivity check (login ke peeche)."""
    try:
        version = db.session.execute(text("SELECT version();")).scalar()
        return f"<h1>Database connected</h1><p>{version}</p>"
    except Exception as error:
        current_app.logger.error("Database connection failed: %s", error)
        return "<h1>Database connection failed</h1><p>Terminal logs check karo.</p>", 500