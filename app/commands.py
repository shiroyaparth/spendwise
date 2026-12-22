import click
from flask import Flask

from app.extensions import db
from app.models import Category
from app.services.auth_service import create_user, set_password

DEFAULT_CATEGORIES = {
    "expense": [
        "Food",
        "Transportation",
        "Shopping",
        "Entertainment",
        "Education",
        "Healthcare",
        "Bills",
        "Other",
    ],
    "income": [
        "Salary",
        "Freelancing",
        "Business",
        "Investments",
        "Other",
    ],
}


def seed_default_categories() -> tuple[int, int]:
    """
    Default categories insert karta hai. Dobara chalane pe duplicates nahi bante.
    (added, skipped) return karta hai. Application context ke andar chalana zaroori hai.
    """
    added = 0
    skipped = 0

    for category_type, names in DEFAULT_CATEGORIES.items():
        for name in names:
            exists = db.session.scalar(
                db.select(Category).where(
                    Category.name == name, Category.type == category_type
                )
            )
            if exists:
                skipped += 1
                continue
            db.session.add(Category(name=name, type=category_type))
            added += 1

    db.session.commit()
    return added, skipped


def register_commands(app: Flask) -> None:
    """Custom CLI commands register karta hai (flask --app run <command>)."""

    @app.cli.command("seed-categories")
    def seed_categories() -> None:
        """Default categories insert karta hai."""
        added, skipped = seed_default_categories()
        click.echo(f"Added {added} categories ({skipped} already existed).")

    @app.cli.command("create-user")
    @click.option("--username", prompt=True, help="Login username.")
    @click.password_option(help="Login password. Omit it to be asked securely.")
    def create_user_command(username: str, password: str) -> None:
        """Login user banata hai (sirf pehla user)."""
        try:
            user = create_user(username, password)
        except ValueError as error:
            raise click.ClickException(str(error))
        click.echo(f"User '{user.username}' created.")

    @app.cli.command("set-password")
    @click.option("--username", prompt=True, help="Existing username.")
    @click.password_option(help="New password. Omit it to be asked securely.")
    def set_password_command(username: str, password: str) -> None:
        """Existing user ka password badalta hai."""
        try:
            user = set_password(username, password)
        except ValueError as error:
            raise click.ClickException(str(error))
        click.echo(f"Password updated for '{user.username}'.")