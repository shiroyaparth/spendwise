from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

# Extensions yahan bante hain, lekin abhi kisi app se bind nahi hain.
# Binding create_app() ke andar init_app() se hoti hai.
db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()