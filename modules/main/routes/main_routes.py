from flask import Blueprint, render_template, current_app, jsonify
from flask_login import login_required, current_user
import requests

from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.inventory.models.inventory_model import InventoryItem

from flask_mail import Message

bp = Blueprint(
    "main",
    __name__,
    url_prefix="/",
    template_folder="../templates/main",
    static_folder="../static/main",
    static_url_path="/static/main"
)


@bp.route("/")
@login_required
def welcome():
    customers_count = Customer.query.count()
    products_count = Item.query.count()

    low_stock_count = InventoryItem.query.filter(
        InventoryItem.on_hand <= InventoryItem.min_quantity
    ).count()

    try:
        res = requests.get("https://api.exchangerate.host/latest?base=USD&symbols=SYP").json()
        usd_rate = round(res["rates"]["SYP"])
    except Exception:
        usd_rate = "—"

    last_activity = "لم يتم تسجيل نشاط بعد"
    quote = "النجاح ليس ضربة حظ، بل نتيجة عمل مستمر وصبر طويل."

    tips = [
        "راجع مخزونك يوميًا لتجنب النقص المفاجئ.",
        "استخدم التصنيفات لتنظيم المنتجات بشكل أفضل.",
        "سجّل كل حركة مالية فور حدوثها.",
    ]

    return render_template(
        "main/welcome.html",
        customers_count=customers_count,
        products_count=products_count,
        low_stock_count=low_stock_count,
        usd_rate=usd_rate,
        last_activity=last_activity,
        quote=quote,
        tips=tips
    )


@bp.route("/test-mail")
def test_mail():
    msg = Message(
        subject="اختبار الإرسال",
        recipients=["Abd.alhajzein@outlook.com"],
        body="إذا وصلتك هالرسالة… فالإرسال شغّال 100٪"
    )
    current_app.extensions['mail'].send(msg)
    return "تم الإرسال"


# ============================================================
# 🔥 Route الفحص — هذا أهم شيء الآن
# ============================================================
@bp.route("/debug-user")
def debug_user():
    return jsonify({
        "is_authenticated": current_user.is_authenticated,
        "user_id": current_user.get_id(),
        "type": str(type(current_user))
    })