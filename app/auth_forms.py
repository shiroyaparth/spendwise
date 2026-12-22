from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, EqualTo, Length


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


class RegisterForm(FlaskForm):
    # Username/password ke asli rules (length, characters) auth_service mein hain,
    # taaki web form aur CLI dono wahi rules use karein.
    username = StringField(
        "Username",
        filters=[lambda value: value.strip() if value else value],
        validators=[
            DataRequired(message="Username is required."),
            Length(max=50, message="Username is too long."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(max=128, message="Password is too long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords do not match."),
        ],
    )