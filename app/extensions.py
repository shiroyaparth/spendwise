from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import MetaData

# Constraint naming convention: Alembic migrations ko predictable names milte hain.
# Note: "ck" mein %(constraint_name)s hai, isliye CheckConstraint ko hamesha
# chhota naam do (jaise "amount_positive"); prefix convention khud lagayega.
naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# Extensions yahan bante hain, lekin abhi kisi app se bind nahi hain.
# Binding create_app() ke andar init_app() se hoti hai.
db = SQLAlchemy(metadata=MetaData(naming_convention=naming_convention))
migrate = Migrate()
csrf = CSRFProtect()

login_manager = LoginManager()
login_manager.login_view = "auth.login"
# "basic": IP/browser badalne par session "not fresh" hota hai, logout nahi.
# ("strong" mein logout ho jata hai, mobile network par irritating hai.)
login_manager.session_protection = "basic"

# Client ko uske IP se pehchanta hai (proxy ke peeche ProxyFix ke baad sahi IP milta hai)
limiter = Limiter(key_func=get_remote_address)