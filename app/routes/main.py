from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import text

from app.extensions import db

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def dashboard():
    """Dashboard page. Real stats Phase 5 mein aayenge."""
    return render_template("dashboard.html")


@main_bp.route("/hello/<name>")
def hello(name):
    """Dynamic route demo: URL ka <name> part function argument ban jata hai."""
    return render_template("hello.html", name=name)


@main_bp.route("/demo/greet", methods=["GET", "POST"])
def demo_greet():
    """GET/POST + request.form + flash + redirect (PRG pattern) ka demo."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()

        if not name:
            flash("Naam khali nahi ho sakta.", "danger")
        else:
            flash(f"Namaste, {name}! Form successfully submit hua.", "success")

        # POST ke baad redirect: refresh karne pe form dobara submit nahi hoga
        return redirect(url_for("main.demo_greet"))

    return render_template("demo_form.html")


@main_bp.route("/db-check")
def db_check():
    """Phase 1 ka database connectivity check."""
    try:
        version = db.session.execute(text("SELECT version();")).scalar()
        return f"<h1>Database connected</h1><p>{version}</p>"
    except Exception as error:
        current_app.logger.error("Database connection failed: %s", error)
        return "<h1>Database connection failed</h1><p>Terminal logs check karo.</p>", 500