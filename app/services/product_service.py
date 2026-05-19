from collections import Counter
from datetime import date

from app import db
from app.models import Product
from app.utils import calculate_expiry_date, get_status_by_expiry


def create_product(
    user_id,
    name,
    category,
    quantity,
    stock_count,
    min_stock,
    purchase_date,
    storage_days,
    source="manual"
):
    expiry_date = calculate_expiry_date(purchase_date, storage_days)
    status = get_status_by_expiry(expiry_date, date.today())

    product = Product(
        user_id=user_id,
        name=name,
        category=category,
        quantity=quantity,
        stock_count=stock_count,
        min_stock=min_stock,
        purchase_date=purchase_date,
        storage_days=storage_days,
        expiry_date=expiry_date,
        status=status,
        source=source
    )
    db.session.add(product)
    db.session.commit()
    return product


def update_product(product, name, category, quantity, stock_count, min_stock, purchase_date, storage_days):
    product.name = name
    product.category = category
    product.quantity = quantity
    product.stock_count = stock_count
    product.min_stock = min_stock
    product.purchase_date = purchase_date
    product.storage_days = storage_days
    product.expiry_date = calculate_expiry_date(purchase_date, storage_days)
    product.status = get_status_by_expiry(product.expiry_date, date.today())

    db.session.commit()
    return product


def refresh_all_statuses(user_id):
    products = Product.query.filter_by(user_id=user_id, is_deleted=False).all()
    today = date.today()

    for product in products:
        product.status = get_status_by_expiry(product.expiry_date, today)

    db.session.commit()


def get_dashboard_stats(user_id):
    refresh_all_statuses(user_id)

    products = Product.query.filter_by(user_id=user_id, is_deleted=False).all()
    total = len(products)
    fresh = len([p for p in products if p.status == "fresh"])
    expiring = len([p for p in products if p.status == "expiring"])
    expired = len([p for p in products if p.status == "expired"])
    manual_count = len([p for p in products if p.source == "manual"])
    receipt_count = len([p for p in products if p.source == "receipt"])
    categories_count = len(set(p.category for p in products if p.category))
    low_stock_count = len([p for p in products if p.stock_count <= p.min_stock])

    return {
        "total": total,
        "fresh": fresh,
        "expiring": expiring,
        "expired": expired,
        "manual_count": manual_count,
        "receipt_count": receipt_count,
        "categories_count": categories_count,
        "low_stock_count": low_stock_count,
    }


def get_attention_products(user_id, limit=5):
    refresh_all_statuses(user_id)
    return Product.query.filter(
        Product.user_id == user_id,
        Product.is_deleted.is_(False),
        Product.status.in_(["expiring", "expired"])
    ).order_by(Product.expiry_date.asc()).limit(limit).all()


def get_category_stats(user_id, limit=5):
    products = Product.query.filter_by(user_id=user_id, is_deleted=False).all()
    category_counter = Counter(p.category for p in products if p.category)
    return category_counter.most_common(limit)


def get_low_stock_products(user_id):
    return Product.query.filter(
        Product.user_id == user_id,
        Product.is_deleted.is_(False),
        Product.stock_count <= Product.min_stock
    ).order_by(Product.name.asc()).all()