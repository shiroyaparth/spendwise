import re

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128
MAX_USERNAME_LENGTH = 50
USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]+$")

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


def count_users() -> int:
    return len(db.session.scalars(db.select(User.id)).all())


def create_user(username: str, password: str) -> User:
    """Pehla (aur akela) user banata hai. Validation fail ya user pehle se ho toh ValueError."""
    username = normalize_username(username)
    _validate_username(username)
    _validate_password(password)

    if count_users() > 0:
        raise ValueError(
            "A user already exists. SpendWise is single-user; "
            "use 'set-password' to change the password."
        )

    user = User(username=username, password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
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