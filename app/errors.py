from flask import Flask, make_response, render_template
from flask_limiter.errors import RateLimitExceeded
from flask_wtf.csrf import CSRFError

from app.extensions import db


def _render_error(status_code: int, title: str, message: str):
    return render_template(
        "error.html", status_code=status_code, title=title, message=message
    ), status_code


def register_error_handlers(app: Flask) -> None:
    """Custom error pages. Users ko kabhi internal details nahi dikhte."""

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return _render_error(
            400,
            "Form expired",
            "Your form session expired or was invalid. Go back, refresh the page and try again.",
        )

    @app.errorhandler(RateLimitExceeded)
    def handle_rate_limit(error):
        return _render_error(
            429,
            "Too many attempts",
            "Too many failed attempts. Please wait a few minutes and try again.",
        )

    @app.errorhandler(404)
    def handle_not_found(error):
        return _render_error(404, "Page not found", "The page you are looking for does not exist.")

    @app.errorhandler(405)
    def handle_method_not_allowed(error):
        body, status_code = _render_error(
            405, "Method not allowed", "This URL does not support that action."
        )
        response = make_response(body, status_code)
        # HTTP rule: 405 response mein Allow header hona chahiye
        if error.valid_methods:
            response.headers["Allow"] = ", ".join(error.valid_methods)
        return response

    @app.errorhandler(500)
    def handle_server_error(error):
        # Failed request ke baad session ko clean state mein lao
        try:
            db.session.rollback()
        except Exception:
            app.logger.exception("Rollback failed inside the 500 handler")
        return _render_error(
            500,
            "Something went wrong",
            "An unexpected error occurred. Please try again. If it keeps happening, check the server logs.",
        )