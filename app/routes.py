from datetime import date, datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import or_

from app import db
from app.forms import LoginForm, ProductForm, ReceiptUploadForm, RegisterForm
from app.models import ActionLog, Product, Receipt, User
from app.services.log_service import log_action
from app.services.mail_service import send_email_notification, send_supplier_request
from app.services.product_service import (
    create_product,
    get_attention_products,
    get_category_stats,
    get_dashboard_stats,
    get_low_stock_products,
    refresh_all_statuses,
    update_product,
)
from app.services.receipt_service import (
    build_confirmed_receipt_data,
    build_receipt_preview,
    create_receipt_record,
    fetch_latest_receipt_mock,
    get_last_receipt,
    get_receipt_data,
    import_products_from_receipt_data,
    save_receipt_file,
)
from app.services.recipe_service import (
    get_recipe_detail_for_user,
    get_recipes_for_user,
)
from app.utils import allowed_file

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if not current_user.is_authenticated:
        return redirect(url_for("main.login"))

    stats = get_dashboard_stats(current_user.id)
    recent_products = Product.query.filter_by(
        user_id=current_user.id,
        is_deleted=False
    ).order_by(Product.created_at.desc()).limit(5).all()

    attention_products = get_attention_products(current_user.id, limit=5)
    category_stats = get_category_stats(current_user.id, limit=5)
    recent_actions = ActionLog.query.filter_by(
        user_id=current_user.id
    ).order_by(ActionLog.created_at.desc()).limit(8).all()
    low_stock_products = get_low_stock_products(current_user.id)

    return render_template(
        "index.html",
        stats=stats,
        recent_products=recent_products,
        attention_products=attention_products,
        category_stats=category_stats,
        recent_actions=recent_actions,
        low_stock_products=low_stock_products
    )


@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = RegisterForm()

    if form.validate_on_submit():
        user = User(
            username=form.username.data.strip(),
            email=form.email.data.strip().lower()
        )
        user.set_password(form.password.data)

        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Аккаунт успешно создан. Добро пожаловать!", "success")
        return redirect(url_for("main.index"))

    return render_template("register.html", form=form)


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            flash("Вы успешно вошли в систему.", "success")
            return redirect(url_for("main.index"))

        flash("Неверный email или пароль.", "danger")

    return render_template("login.html", form=form)


@main_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Вы вышли из аккаунта.", "info")
    return redirect(url_for("main.login"))


@main_bp.route("/products")
@login_required
def products():
    refresh_all_statuses(current_user.id)

    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()
    sort_by = request.args.get("sort", "expiry_asc").strip()

    query = Product.query.filter_by(user_id=current_user.id, is_deleted=False)

    if q:
        search_mask = f"%{q}%"
        query = query.filter(
            or_(
                Product.name.ilike(search_mask),
                Product.category.ilike(search_mask)
            )
        )

    if status_filter in {"fresh", "expiring", "expired"}:
        query = query.filter_by(status=status_filter)

    sort_map = {
        "expiry_asc": Product.expiry_date.asc(),
        "expiry_desc": Product.expiry_date.desc(),
        "purchase_desc": Product.purchase_date.desc(),
        "purchase_asc": Product.purchase_date.asc(),
        "name_asc": Product.name.asc(),
        "name_desc": Product.name.desc(),
        "category_asc": Product.category.asc(),
    }

    query = query.order_by(sort_map.get(sort_by, Product.expiry_date.asc()))
    products_list = query.all()

    expired_count = Product.query.filter_by(
        user_id=current_user.id,
        status="expired",
        is_deleted=False
    ).count()

    return render_template(
        "products.html",
        products=products_list,
        status_filter=status_filter,
        q=q,
        sort_by=sort_by,
        expired_count=expired_count
    )


@main_bp.route("/products/add", methods=["GET", "POST"])
@login_required
def add_product():
    form = ProductForm()

    if form.validate_on_submit():
        product = create_product(
            user_id=current_user.id,
            name=form.name.data,
            category=form.category.data,
            quantity=form.quantity.data,
            stock_count=form.stock_count.data,
            min_stock=form.min_stock.data,
            purchase_date=form.purchase_date.data,
            storage_days=form.storage_days.data,
            source="manual"
        )
        log_action(current_user.id, "create", "product", f'Добавлен продукт "{product.name}" вручную.')
        flash("Продукт успешно добавлен.", "success")
        return redirect(url_for("main.products"))

    return render_template("product_form.html", form=form, title="Добавить продукт")


@main_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit_product(product_id):
    product = Product.query.filter_by(
        id=product_id,
        user_id=current_user.id,
        is_deleted=False
    ).first_or_404()

    form = ProductForm(obj=product)

    if form.validate_on_submit():
        update_product(
            product=product,
            name=form.name.data,
            category=form.category.data,
            quantity=form.quantity.data,
            stock_count=form.stock_count.data,
            min_stock=form.min_stock.data,
            purchase_date=form.purchase_date.data,
            storage_days=form.storage_days.data,
        )
        log_action(current_user.id, "update", "product", f'Обновлён продукт "{product.name}".')
        flash("Продукт успешно обновлён.", "success")
        return redirect(url_for("main.products"))

    return render_template("product_form.html", form=form, title="Редактировать продукт")


@main_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@login_required
def delete_product(product_id):
    product = Product.query.filter_by(
        id=product_id,
        user_id=current_user.id,
        is_deleted=False
    ).first_or_404()

    product.is_deleted = True
    product.deleted_at = datetime.utcnow()
    db.session.commit()

    log_action(current_user.id, "trash", "product", f'Продукт "{product.name}" перемещён в корзину.')
    flash("Продукт перемещён в корзину.", "warning")
    return redirect(url_for("main.products"))


@main_bp.route("/products/<int:product_id>/supplier", methods=["POST"])
@login_required
def notify_supplier(product_id):
    product = Product.query.filter_by(
        id=product_id,
        user_id=current_user.id,
        is_deleted=False
    ).first_or_404()

    if not product.is_low_stock:
        flash("Для этого товара сейчас не требуется сообщение поставщику.", "info")
        return redirect(url_for("main.products"))

    success, message = send_supplier_request(current_app.config, product)

    if success:
        log_action(
            current_user.id,
            "supplier_request",
            "product",
            f'Отправлен запрос поставщику по товару "{product.name}".'
        )

    flash(message, "success" if success else "danger")
    return redirect(url_for("main.products"))


@main_bp.route("/products/delete-expired", methods=["POST"])
@login_required
def delete_expired_products():
    refresh_all_statuses(current_user.id)

    expired_products = Product.query.filter_by(
        user_id=current_user.id,
        status="expired",
        is_deleted=False
    ).all()

    if not expired_products:
        flash("Просроченных продуктов нет.", "info")
        return redirect(url_for("main.products"))

    count = len(expired_products)
    now = datetime.utcnow()

    for product in expired_products:
        product.is_deleted = True
        product.deleted_at = now

    db.session.commit()
    log_action(current_user.id, "bulk_trash", "product", f"Просроченных продуктов отправлено в корзину: {count}.")
    flash(f"Просроченных продуктов отправлено в корзину: {count}.", "success")
    return redirect(url_for("main.products"))


@main_bp.route("/trash")
@login_required
def trash():
    deleted_products = Product.query.filter_by(
        user_id=current_user.id,
        is_deleted=True
    ).order_by(Product.deleted_at.desc()).all()

    return render_template("trash.html", products=deleted_products)


@main_bp.route("/trash/<int:product_id>/restore", methods=["POST"])
@login_required
def restore_product(product_id):
    product = Product.query.filter_by(
        id=product_id,
        user_id=current_user.id,
        is_deleted=True
    ).first_or_404()

    product.is_deleted = False
    product.deleted_at = None
    db.session.commit()

    log_action(current_user.id, "restore", "product", f'Продукт "{product.name}" восстановлен из корзины.')
    flash("Продукт восстановлен.", "success")
    return redirect(url_for("main.trash"))


@main_bp.route("/trash/<int:product_id>/delete", methods=["POST"])
@login_required
def permanent_delete_product(product_id):
    product = Product.query.filter_by(
        id=product_id,
        user_id=current_user.id,
        is_deleted=True
    ).first_or_404()

    product_name = product.name
    db.session.delete(product)
    db.session.commit()

    log_action(current_user.id, "permanent_delete", "product", f'Продукт "{product_name}" удалён навсегда.')
    flash("Продукт удалён навсегда.", "danger")
    return redirect(url_for("main.trash"))


@main_bp.route("/trash/clear", methods=["POST"])
@login_required
def clear_trash():
    deleted_products = Product.query.filter_by(
        user_id=current_user.id,
        is_deleted=True
    ).all()

    if not deleted_products:
        flash("Корзина уже пуста.", "info")
        return redirect(url_for("main.trash"))

    count = len(deleted_products)

    for product in deleted_products:
        db.session.delete(product)

    db.session.commit()
    log_action(current_user.id, "clear_trash", "product", f"Корзина очищена. Удалено товаров: {count}.")
    flash(f"Корзина очищена. Удалено товаров: {count}.", "success")
    return redirect(url_for("main.trash"))


@main_bp.route("/recipes")
@login_required
def recipes():
    recipe_cards = get_recipes_for_user(current_user.id)
    return render_template("recipes.html", recipe_cards=recipe_cards)


@main_bp.route("/recipes/<int:recipe_id>")
@login_required
def recipe_detail(recipe_id):
    recipe_data = get_recipe_detail_for_user(current_user.id, recipe_id)
    return render_template("recipe_detail.html", recipe_data=recipe_data)


@main_bp.route("/receipts", methods=["GET", "POST"])
@login_required
def receipts():
    form = ReceiptUploadForm()

    if form.validate_on_submit():
        file = form.receipt_image.data

        if not allowed_file(file.filename, current_app.config["ALLOWED_EXTENSIONS"]):
            flash("Недопустимый формат файла. Разрешены png, jpg, jpeg, webp.", "danger")
            return redirect(url_for("main.receipts"))

        filename, save_path = save_receipt_file(file, current_app.config["UPLOAD_FOLDER"])
        receipt_data = fetch_latest_receipt_mock(save_path)

        session["pending_receipt"] = receipt_data
        session["pending_filename"] = filename

        flash("Чек загружен. Проверьте найденные товары перед импортом.", "info")
        return redirect(url_for("main.confirm_receipt"))

    last_receipt = get_last_receipt(current_user.id)
    latest_receipt_data = get_receipt_data(last_receipt)
    receipt_preview = build_receipt_preview(latest_receipt_data)

    return render_template(
        "receipts.html",
        form=form,
        latest_receipt_data=latest_receipt_data,
        receipt_preview=receipt_preview,
        last_receipt=last_receipt
    )


@main_bp.route("/receipts/confirm", methods=["GET", "POST"])
@login_required
def confirm_receipt():
    pending_receipt = session.get("pending_receipt")
    pending_filename = session.get("pending_filename")

    if not pending_receipt or not pending_filename:
        flash("Нет чека для подтверждения.", "warning")
        return redirect(url_for("main.receipts"))

    receipt_preview = build_receipt_preview(pending_receipt)

    if request.method == "POST":
        confirmed_data = build_confirmed_receipt_data(request.form, pending_receipt)

        if not confirmed_data["items"]:
            flash("Нужно выбрать хотя бы один товар для импорта.", "danger")
            return redirect(url_for("main.confirm_receipt"))

        create_receipt_record(current_user.id, pending_filename, confirmed_data)
        created_products = import_products_from_receipt_data(current_user.id, confirmed_data)

        log_action(
            current_user.id,
            "import",
            "receipt",
            f'Импортирован чек "{pending_filename}". Добавлено товаров: {len(created_products)}.'
        )

        session.pop("pending_receipt", None)
        session.pop("pending_filename", None)

        flash(f"Импорт подтверждён. Добавлено товаров: {len(created_products)}.", "success")
        return redirect(url_for("main.products"))

    return render_template(
        "confirm_receipt.html",
        receipt_data=pending_receipt,
        receipt_preview=receipt_preview,
        pending_filename=pending_filename
    )


@main_bp.route("/history")
@login_required
def history():
    receipts_list = Receipt.query.filter_by(
        user_id=current_user.id
    ).order_by(Receipt.uploaded_at.desc()).all()

    products_from_receipts = Product.query.filter_by(
        user_id=current_user.id,
        source="receipt",
        is_deleted=False
    ).order_by(Product.created_at.desc()).all()

    action_logs = ActionLog.query.filter_by(
        user_id=current_user.id
    ).order_by(ActionLog.created_at.desc()).limit(50).all()

    return render_template(
        "history.html",
        receipts=receipts_list,
        products=products_from_receipts,
        action_logs=action_logs
    )


@main_bp.route("/notifications", methods=["GET", "POST"])
@login_required
def notifications():
    refresh_all_statuses(current_user.id)

    products_to_notify = Product.query.filter(
        Product.user_id == current_user.id,
        Product.is_deleted.is_(False),
        Product.status.in_(["expiring", "expired"])
    ).order_by(Product.expiry_date.asc()).all()

    if request.method == "POST":
        success, message = send_email_notification(current_app.config, products_to_notify)
        if success:
            log_action(current_user.id, "notify", "email", f"Отправлено уведомление по {len(products_to_notify)} продуктам.")
        flash(message, "success" if success else "danger")
        return redirect(url_for("main.notifications"))

    return render_template("notifications.html", products=products_to_notify, today=date.today())