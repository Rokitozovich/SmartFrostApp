from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FileField,
    IntegerField,
    PasswordField,
    StringField,
    SubmitField,
)
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, ValidationError

from app.models import User


class RegisterForm(FlaskForm):
    username = StringField("Имя пользователя", validators=[DataRequired(), Length(min=2, max=80)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Пароль", validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField(
        "Подтвердите пароль",
        validators=[DataRequired(), EqualTo("password", message="Пароли не совпадают.")]
    )
    submit = SubmitField("Зарегистрироваться")

    def validate_email(self, field):
        email = field.data.strip().lower()
        if User.query.filter_by(email=email).first():
            raise ValidationError("Пользователь с такой почтой уже существует.")

    def validate_username(self, field):
        username = field.data.strip()
        if User.query.filter_by(username=username).first():
            raise ValidationError("Такое имя пользователя уже занято.")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Пароль", validators=[DataRequired()])
    remember = BooleanField("Запомнить меня")
    submit = SubmitField("Войти")


class ProductForm(FlaskForm):
    name = StringField("Название продукта", validators=[DataRequired(), Length(max=120)])
    category = StringField("Категория", validators=[DataRequired(), Length(max=80)])
    quantity = StringField("Количество", validators=[Length(max=50)])
    stock_count = IntegerField("Текущий остаток", validators=[DataRequired(), NumberRange(min=0, max=9999)])
    min_stock = IntegerField("Минимальный остаток", validators=[DataRequired(), NumberRange(min=0, max=9999)])
    purchase_date = DateField("Дата покупки", validators=[DataRequired()], format="%Y-%m-%d")
    storage_days = IntegerField(
        "Срок хранения (в днях)",
        validators=[DataRequired(), NumberRange(min=1, max=365)]
    )
    submit = SubmitField("Сохранить")


class ReceiptUploadForm(FlaskForm):
    receipt_image = FileField("Изображение чека", validators=[DataRequired()])
    submit = SubmitField("Загрузить")