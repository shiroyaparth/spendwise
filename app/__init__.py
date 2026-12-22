from flask import Flask

from app import models  # noqa: F401  (models register karne ke liye import zaroori hai)
from app.auth import register_auth
from app.commands import register_commands
from app.errors import register_error_handlers
from app.extensions import csrf, db, login_manager, migrate
from app.routes import register_blueprints
from config import DevelopmentConfig


def create_app(config_class=DevelopmentConfig) -> Flask:
    """Application factory: ek configured Flask app banake return karta hai."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Extensions ko app ke saath bind karo
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)  # CSRF check pehle register hota hai, isliye auth check se pehle chalta hai
    login_manager.init_app(app)

    # Blueprints, auth hook, error pages aur CLI commands register karo
    register_blueprints(app)
    register_auth(app)
    register_error_handlers(app)
    register_commands(app)

    return app