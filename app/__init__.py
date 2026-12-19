from flask import Flask
from sqlalchemy import text

from app.extensions import db, migrate
from config import DevelopmentConfig


def create_app(config_class=DevelopmentConfig) -> Flask:
    """Application factory: ek configured Flask app banake return karta hai."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Extensions ko app ke saath bind karo
    db.init_app(app)
    migrate.init_app(app, db)

    # Phase 1 ke liye temporary routes (Phase 2 mein Blueprints se replace honge)
    @app.route("/")
    def index():
        return "<h1>SpendWise is running!</h1>"

    @app.route("/db-check")
    def db_check():
        try:
            version = db.session.execute(text("SELECT version();")).scalar()
            return f"<h1>Database connected</h1><p>{version}</p>"
        except Exception as error:
            app.logger.error("Database connection failed: %s", error)
            return "<h1>Database connection failed</h1><p>Terminal logs check karo.</p>", 500

    
    return app