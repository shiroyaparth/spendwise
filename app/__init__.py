from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from app import models  # noqa: F401  (models register karne ke liye import zaroori hai)
from app.auth import register_auth
from app.commands import register_commands
from app.errors import register_error_handlers
from app.extensions import csrf, db, limiter, login_manager, migrate
from app.routes import register_blueprints
from app.security import register_security
from config import INSECURE_DEFAULT_SECRET_KEY, get_config

MIN_SECRET_KEY_LENGTH = 32


def _ensure_secure_secret_key(app: Flask) -> None:
    """Production mein kamzor ya default SECRET_KEY par app start hi nahi hoti."""
    if app.debug or app.testing:
        return
    key = app.config.get("SECRET_KEY") or ""
    if key == INSECURE_DEFAULT_SECRET_KEY or len(key) < MIN_SECRET_KEY_LENGTH:
        raise RuntimeError(
            "Refusing to start: SECRET_KEY is missing, is the insecure default, or is shorter "
            f"than {MIN_SECRET_KEY_LENGTH} characters. Generate one with: "
            'python -c "import secrets; print(secrets.token_hex(32))"'
        )


def create_app(config_class=None) -> Flask:
    """Application factory: ek configured Flask app banake return karta hai."""
    app = Flask(__name__)
    # config_class na diya ho toh APP_ENV se chuno (development / production)
    app.config.from_object(config_class or get_config())

    # Kuch bhi bind karne se pehle: galat config par turant ruk jao
    _ensure_secure_secret_key(app)

    # Reverse proxy ke peeche asli client IP aur HTTPS scheme sahi milne ke liye
    proxy_count = app.config["TRUSTED_PROXY_COUNT"]
    if proxy_count:
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=proxy_count, x_proto=proxy_count, x_host=proxy_count
        )

    # Extensions ko app ke saath bind karo
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)  # CSRF check pehle register hota hai, isliye auth check se pehle chalta hai
    login_manager.init_app(app)
    limiter.init_app(app)

    # Blueprints, auth hook, headers, error pages aur CLI commands register karo
    register_blueprints(app)
    register_auth(app)
    register_security(app)
    register_error_handlers(app)
    register_commands(app)

    return app