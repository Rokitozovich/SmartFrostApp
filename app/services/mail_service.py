import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def build_notification_html(products):
    items_html = "".join(
        f"<li><strong>{product.name}</strong> - срок до {product.expiry_date.strftime('%d.%m.%Y')}</li>"
        for product in products
    )

    return f"""
    <html>
      <body>
        <h2>Уведомление SmartFrost</h2>
        <p>Следующие продукты требуют внимания:</p>
        <ul>
            {items_html}
        </ul>
        <p>Проверьте холодильник вовремя.</p>
      </body>
    </html>
    """


def build_supplier_request_html(product):
    return f"""
    <html>
      <body>
        <h2>Запрос поставщику</h2>
        <p>Требуется пополнение запаса товара.</p>
        <ul>
            <li><strong>Продукт:</strong> {product.name}</li>
            <li><strong>Категория:</strong> {product.category}</li>
            <li><strong>Текущий остаток:</strong> {product.stock_count}</li>
            <li><strong>Минимальный остаток:</strong> {product.min_stock}</li>
            <li><strong>Количество:</strong> {product.quantity or "-"}</li>
        </ul>
        <p>Просьба рассмотреть поставку данного товара.</p>
      </body>
    </html>
    """


def send_email(config, subject, recipient, html_body):
    if not config.get("MAIL_USERNAME") or not config.get("MAIL_PASSWORD"):
        return False, "Почтовые настройки не заполнены."

    sender = config.get("MAIL_DEFAULT_SENDER")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
            server.sendmail(sender, recipient, msg.as_string())
        return True, "Письмо успешно отправлено."
    except Exception as e:
        return False, f"Ошибка отправки письма: {e}"


def send_email_notification(config, products):
    if not products:
        return False, "Нет продуктов для уведомления."

    subject = "SmartFrost - продукты с истекающим сроком"
    recipient = config.get("MAIL_RECIPIENT")
    html_body = build_notification_html(products)

    return send_email(config, subject, recipient, html_body)


def send_supplier_request(config, product):
    recipient = config.get("MAIL_SUPPLIER_RECIPIENT") or config.get("MAIL_RECIPIENT")
    if not recipient:
        return False, "Email поставщика не настроен."

    subject = f"SmartFrost - запрос на пополнение товара: {product.name}"
    html_body = build_supplier_request_html(product)

    return send_email(config, subject, recipient, html_body)