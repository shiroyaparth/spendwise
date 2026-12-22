from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Saare blueprints ko app mein register karta hai."""
    # Imports function ke andar hain taaki circular import na ho
    from app.routes.analytics import analytics_bp
    from app.routes.auth import auth_bp
    from app.routes.budgets import budgets_bp
    from app.routes.main import main_bp
    from app.routes.transactions import transactions_bp

    app.register_blueprint(auth_bp)  # /login, /logout (koi prefix nahi)
    app.register_blueprint(main_bp)
    app.register_blueprint(transactions_bp, url_prefix="/transactions")
    app.register_blueprint(budgets_bp, url_prefix="/budgets")
    app.register_blueprint(analytics_bp, url_prefix="/analytics")