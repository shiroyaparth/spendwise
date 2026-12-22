from urllib.parse import urlparse

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from app.auth_forms import LoginForm, RegisterForm
from app.extensions import limiter
from app.services.auth_service import authenticate, create_user

auth_bp = Blueprint("auth", __name__)


def safe_next_url(target: str | None) -> str | None:
    """Sirf apni site ka relative path allow karta hai (open redirect se bachav)."""
    if not target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return None
    # "//evil.com" aur "/\evil.com" browsers mein dusri site ban jate hain
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    return target


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit(
    "5 per minute;20 per hour",
    methods=["POST"],
    # Sirf failed attempts count hote hain: success par redirect (302) aata hai
    deduct_when=lambda response: response.status_code != 302,
)
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        user = authenticate(form.username.data, form.password.data)
        if user is not None:
            login_user(user)
            return redirect(safe_next_url(request.args.get("next")) or url_for("main.dashboard"))
        # Same message chahe username galat ho ya password
        flash("Invalid username or password.", "danger")

    return render_template("login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])  # saari POST attempts count hoti hain
def register():
    # Kill switch: REGISTRATION_ENABLED=0 par page exist hi nahi karta
    if not current_app.config["REGISTRATION_ENABLED"]:
        abort(404)
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        try:
            user = create_user(form.username.data, form.password.data)
        except ValueError as error:
            flash(str(error), "danger")
        else:
            login_user(user)  # register ke baad seedha login
            flash("Welcome to SpendWise! Your account has been created.", "success")
            return redirect(url_for("main.dashboard"))

    return render_template("register.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))