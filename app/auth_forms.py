from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, Length


class LoginForm(FlaskForm):
    username = StringField(
        "Username",
        filters=[lambda value: value.strip() if value else value],
        validators=[
            DataRequired(message="Username is required."),
            Length(max=50, message="Username is too long."),
        ],
    )
    # Length limit: bahut lamba password hash karwa ke server ko dhima na kiya ja sake
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(max=128, message="Password is too long."),
        ],
    )