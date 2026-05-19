import json
from datetime import date, timedelta
from pathlib import Path

from app import db
from app.models import Receipt
from app.services.product_service import create_product
from app.utils import normalize_filename


def save_receipt_file(file_storage, upload_folder):
    filename = normalize_filename(file_storage.filename)
    save_path = Path(upload_folder) / filename
    file_storage.save(save_path)
    return filename, save_path


def fetch_latest_receipt_mock(file_path=None):
    filename = Path(file_path).name if file_path else "demo_receipt.jpg"
    today = date.today()

    return {
        "store": "Smart Market",
        "receipt_number": f"R-{today.strftime('%Y%m%d')}",
        "purchase_date": str(today),
        "source_file": filename,
        "items": [
            {
                "name": "Молоко",
                "category": "Молочные продукты",
                "quantity": "1 л",
                "stock_count": 1,
                "min_stock": 1,
                "storage_days": 5
            },
            {
                "name": "Сыр",
                "category": "Молочные продукты",
                "quantity": "300 г",
                "stock_count": 1,
                "min_stock": 1,
                "storage_days": 10
            },
            {
                "name": "Яблоки",
                "category": "Фрукты",
                "quantity": "1 кг",
                "stock_count": 1,
                "min_stock": 1,
                "storage_days": 7
            },
            {
                "name": "Куриное филе",
                "category": "Мясо",
                "quantity": "500 г",
                "stock_count": 1,
                "min_stock": 1,
                "storage_days": 3
            }
        ]
    }


def create_receipt_record(user_id, filename, parsed_data):
    receipt = Receipt(
        user_id=user_id,
        filename=filename,
        parsed_data=json.dumps(parsed_data, ensure_ascii=False)
    )
    db.session.add(receipt)
    db.session.commit()
    return receipt


def import_products_from_receipt_data(user_id, receipt_data):
    purchase_date = date.fromisoformat(receipt_data["purchase_date"])
    created_products = []

    for item in receipt_data.get("items", []):
        product = create_product(
            user_id=user_id,
            name=item["name"],
            category=item["category"],
            quantity=item.get("quantity", ""),
            stock_count=item.get("stock_count", 1),
            min_stock=item.get("min_stock", 1),
            purchase_date=purchase_date,
            storage_days=item["storage_days"],
            source="receipt"
        )
        created_products.append(product)

    return created_products


def get_last_receipt(user_id):
    return Receipt.query.filter_by(user_id=user_id).order_by(Receipt.uploaded_at.desc()).first()


def get_receipt_data(receipt):
    if not receipt or not receipt.parsed_data:
        return None

    try:
        return json.loads(receipt.parsed_data)
    except json.JSONDecodeError:
        return None


def build_receipt_preview(receipt_data):
    if not receipt_data:
        return []

    purchase_date = date.fromisoformat(receipt_data["purchase_date"])
    preview = []

    for item in receipt_data.get("items", []):
        expiry_date = purchase_date + timedelta(days=item["storage_days"])
        preview.append({
            "name": item["name"],
            "category": item["category"],
            "quantity": item.get("quantity", ""),
            "stock_count": item.get("stock_count", 1),
            "min_stock": item.get("min_stock", 1),
            "storage_days": item["storage_days"],
            "expiry_date": expiry_date.strftime("%d.%m.%Y")
        })

    return preview


def build_confirmed_receipt_data(form_data, pending_receipt):
    row_count = int(form_data.get("row_count", 0))
    selected_indices = set(form_data.getlist("selected_indices"))

    items = []
    for i in range(row_count):
        if str(i) not in selected_indices:
            continue

        name = form_data.get(f"name_{i}", "").strip()
        category = form_data.get(f"category_{i}", "").strip() or "Без категории"
        quantity = form_data.get(f"quantity_{i}", "").strip()

        if not name:
            continue

        try:
            storage_days = int(form_data.get(f"storage_days_{i}", "1"))
            if storage_days < 1:
                storage_days = 1
        except ValueError:
            storage_days = 1

        try:
            stock_count = int(form_data.get(f"stock_count_{i}", "1"))
            if stock_count < 0:
                stock_count = 0
        except ValueError:
            stock_count = 1

        try:
            min_stock = int(form_data.get(f"min_stock_{i}", "1"))
            if min_stock < 0:
                min_stock = 0
        except ValueError:
            min_stock = 1

        items.append({
            "name": name,
            "category": category,
            "quantity": quantity,
            "stock_count": stock_count,
            "min_stock": min_stock,
            "storage_days": storage_days
        })

    return {
        "store": form_data.get("store", pending_receipt["store"]).strip() or pending_receipt["store"],
        "receipt_number": form_data.get("receipt_number", pending_receipt["receipt_number"]).strip() or pending_receipt["receipt_number"],
        "purchase_date": form_data.get("purchase_date", pending_receipt["purchase_date"]),
        "source_file": pending_receipt.get("source_file", ""),
        "items": items
    }