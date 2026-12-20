import click
from flask import Flask

from app.extensions import db
from app.models import Category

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


def register_commands(app: Flask) -> None:
    """Custom CLI commands register karta hai (flask --app run <command>)."""

    @app.cli.command("seed-categories")
    def seed_categories() -> None:
        """Default categories insert karta hai (dobara chalane pe duplicates nahi bante)."""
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
        click.echo(f"Added {added} categories ({skipped} already existed).")