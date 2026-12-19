from flask import Flask
from app.extensions import csrf, db, migrate
from app.routes import register_blueprints
from config import DevelopmentConfig

def create_app(config_class=DevelopmentConfig) -> Flask:
    """Application factory: ek configured Flask app banake return karta hai."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Extensions ko app ke saath bind karo
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Saare blueprints register karo
    register_blueprints(app)

    return app