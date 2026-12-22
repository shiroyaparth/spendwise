from datetime import date

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user

from app.services.analytics_service import (
    get_category_breakdown,
    get_daily_spending,
    get_monthly_summary,
    month_bounds,
    parse_month,
)

analytics_bp = Blueprint("analytics", __name__)

MIN_MONTHS = 1
MAX_MONTHS = 12


def _selected_month() -> date:
    """?month=YYYY-MM padho; galat ya missing ho toh current month."""
    return parse_month(request.args.get("month")) or date.today().replace(day=1)


@analytics_bp.route("/")
def index():
    """Analytics page. Charts ka data neeche ke JSON endpoints se aata hai."""
    selected = _selected_month()
    return render_template(
        "analytics.html",
        selected_month=selected.strftime("%Y-%m"),
        month_label=selected.strftime("%B %Y"),
    )


@analytics_bp.route("/data/monthly")
def monthly_data():
    # type=int: convert na ho paye (jaise "abc") toh default 6 milta hai
    months = request.args.get("months", 6, type=int)
    months = max(MIN_MONTHS, min(MAX_MONTHS, months))
    return jsonify(get_monthly_summary(current_user.id, months))


@analytics_bp.route("/data/categories")
def category_data():
    """?month=YYYY-MM ho toh us mahine ka data, warna all-time."""
    month = parse_month(request.args.get("month"))
    start, end = month_bounds(month) if month else (None, None)
    return jsonify(get_category_breakdown(current_user.id, start, end))


@analytics_bp.route("/data/daily")
def daily_data():
    return jsonify(get_daily_spending(current_user.id, _selected_month()))