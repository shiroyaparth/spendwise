import re

from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128
MAX_USERNAME_LENGTH = 50
USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]+$")
USERNAME_TAKEN_MESSAGE = "That username is already taken."

# Unknown username par bhi hash verify hota hai, taaki response time se
# pata na chale ki username exist karta hai ya nahi.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def normalize_username(value: str | None) -> str:
    return (value or "").strip().lower()


def _validate_username(username: str) -> None:
    if not username:
        raise ValueError("Username is required.")
    if len(username) > MAX_USERNAME_LENGTH:
        raise ValueError(f"Username can be at most {MAX_USERNAME_LENGTH} characters.")
    if not USERNAME_PATTERN.match(username):
        raise ValueError(
            "Username can only contain letters, numbers, dot, underscore and hyphen."
        )


def _validate_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password can be at most {MAX_PASSWORD_LENGTH} characters.")


def _find_user(username: str) -> User | None:
    return db.session.scalar(db.select(User).where(User.username == username))


def create_user(username: str, password: str) -> User:
    """Naya user banata hai. Validation fail ya username le liya gaya ho toh ValueError."""
    username = normalize_username(username)
    _validate_username(username)
    _validate_password(password)

    if _find_user(username) is not None:
        raise ValueError(USERNAME_TAKEN_MESSAGE)

    user = User(username=username, password_hash=generate_password_hash(password))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        # Do log ek saath same username le rahe hon: DB unique constraint ek ko rokta hai
        db.session.rollback()
        raise ValueError(USERNAME_TAKEN_MESSAGE)
    return user


def set_password(username: str, new_password: str) -> User:
    _validate_password(new_password)
    user = _find_user(normalize_username(username))
    if user is None:
        raise ValueError("No such user.")

    user.password_hash = generate_password_hash(new_password)
    db.session.commit()
    return user


def authenticate(username: str | None, password: str | None) -> User | None:
    """Sahi credentials par User, warna None. Dono failures ka behavior same hai."""
    user = _find_user(normalize_username(username))
    stored_hash = user.password_hash if user else _DUMMY_HASH
    password_ok = check_password_hash(stored_hash, password or "")
    return user if (user is not None and password_ok) else None