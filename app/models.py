from datetime import datetime, date

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False, unique=True)
    email = db.Column(db.String(120), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    products = db.relationship("Product", backref="user", lazy=True, cascade="all, delete-orphan")
    receipts = db.relationship("Receipt", backref="user", lazy=True, cascade="all, delete-orphan")
    actions = db.relationship("ActionLog", backref="user", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.email}>"


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    quantity = db.Column(db.String(50), nullable=True)

    stock_count = db.Column(db.Integer, nullable=False, default=1)
    min_stock = db.Column(db.Integer, nullable=False, default=1)

    purchase_date = db.Column(db.Date, nullable=False)
    storage_days = db.Column(db.Integer, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)

    status = db.Column(db.String(30), nullable=False, default="fresh")
    source = db.Column(db.String(30), nullable=False, default="manual")

    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    deleted_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def update_status(self):
        today = date.today()

        if self.expiry_date < today:
            self.status = "expired"
        elif (self.expiry_date - today).days <= 2:
            self.status = "expiring"
        else:
            self.status = "fresh"

    @property
    def status_label(self):
        labels = {
            "fresh": "Свежий",
            "expiring": "Скоро истекает",
            "expired": "Просрочен"
        }
        return labels.get(self.status, self.status)

    @property
    def source_label(self):
        labels = {
            "manual": "Вручную",
            "receipt": "Из чека"
        }
        return labels.get(self.source, self.source)

    @property
    def is_low_stock(self):
        return self.stock_count <= self.min_stock

    def __repr__(self):
        return f"<Product {self.name}>"


class Receipt(db.Model):
    __tablename__ = "receipts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    filename = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    parsed_data = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f"<Receipt {self.filename}>"


class ActionLog(db.Model):
    __tablename__ = "action_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    action_type = db.Column(db.String(50), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<ActionLog {self.action_type} {self.entity_type}>"


class Recipe(db.Model):
    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False, unique=True)
    category = db.Column(db.String(80), nullable=False)
    short_description = db.Column(db.String(255), nullable=False)
    instructions = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    ingredients = db.relationship(
        "RecipeIngredient",
        backref="recipe",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="RecipeIngredient.id"
    )

    def __repr__(self):
        return f"<Recipe {self.title}>"


class RecipeIngredient(db.Model):
    __tablename__ = "recipe_ingredients"

    id = db.Column(db.Integer, primary_key=True)
    recipe_id = db.Column(db.Integer, db.ForeignKey("recipes.id"), nullable=False, index=True)

    name = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.String(80), nullable=False)

    def __repr__(self):
        return f"<RecipeIngredient {self.name}>"