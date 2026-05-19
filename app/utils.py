from datetime import timedelta
from werkzeug.utils import secure_filename


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def calculate_expiry_date(purchase_date, storage_days: int):
    return purchase_date + timedelta(days=storage_days)


def get_status_by_expiry(expiry_date, today):
    if expiry_date < today:
        return "expired"
    if (expiry_date - today).days <= 2:
        return "expiring"
    return "fresh"


def normalize_filename(filename: str) -> str:
    return secure_filename(filename)