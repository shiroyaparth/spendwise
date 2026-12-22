from flask import Flask, flash, jsonify, redirect, request, url_for
from flask_login import current_user

from app.extensions import db, login_manager
from app.models import User

# Sirf ye endpoints bina login ke khule hain. Baaki sab protected (default-deny).
# main.healthz: hosting platform ka health check, koi data nahi deta.
PUBLIC_ENDPOINTS = {"auth.login", "static", "main.healthz"}


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Har request par session ke user id se User object load karta hai."""
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


@login_manager.unauthorized_handler
def handle_unauthorized():
    """Bina login wali request ka jawab."""
    # Chart ke JSON endpoints ko login page ki HTML nahi, 401 chahiye
    if request.path.startswith("/analytics/data/"):
        return jsonify(error="Authentication required"), 401

    flash("Please log in to continue.", "warning")
    if request.method == "GET":
        # Login ke baad isi page par wapas bhejne ke liye
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
    # POST ke baad GET redirect (jaise delete URL) 405 deta, isliye next nahi
    return redirect(url_for("auth.login"))


def register_auth(app: Flask) -> None:
    @app.before_request
    def require_login():
        endpoint = request.endpoint
        # endpoint None = URL match hi nahi hua (404/405), usse normal error page milne do
        if endpoint is None or endpoint in PUBLIC_ENDPOINTS:
            return None
        if current_user.is_authenticated:
            return None
        return login_manager.unauthorized()