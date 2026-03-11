from flask import Blueprint, render_template, current_app
from utils.auth_middleware import login_required
import requests

# استيراد الموديلات الصحيحة
from models.customers import Customer
from models.items import Item
from models.inventory import InventoryItem

from flask_mail import Message

bp = Blueprint("main", __name__, url_prefix="/")


@bp.route("/")
@login_required
def welcome():
    customers_count = Customer.query.count()
    products_count = Item.query.count()

    # 🔧 إصلاح خطأ المقارنة — استخدام on_hand بدل quantity
    low_stock_count = InventoryItem.query.filter(
        InventoryItem.on_hand <= InventoryItem.min_quantity
    ).count()

    # جلب سعر الدولار الحقيقي
    try:
        res = requests.get("https://api.exchangerate.host/latest?base=USD&symbols=SYP").json()
        usd_rate = round(res["rates"]["SYP"])
    except:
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


# ----------------------------------------------------
# 🔵 Route اختبار إرسال الإيميل
# ----------------------------------------------------
@bp.route("/test-mail")
def test_mail():
    msg = Message(
        subject="اختبار الإرسال",
        recipients=["Abd.alhajzein@outlook.com"],
        body="إذا وصلتك هالرسالة… فالإرسال شغّال 100٪"
    )
    current_app.extensions['mail'].send(msg)
    return "تم الإرسال"