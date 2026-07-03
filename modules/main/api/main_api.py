from flask import Blueprint, jsonify
from rbac.middleware.access_control import permission_required

# نحاول استيراد requests بشكل آمن
try:
    import requests
except Exception:
    requests = None

from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.inventory.models.inventory_model import InventoryItem

bp = Blueprint("main_api", url_prefix="/api/main")


# ============================================================
#   API: Dashboard Summary
# ============================================================
@bp.get("/summary")
@permission_required("dashboard.view")
def api_summary():
    customers_count = Customer.query.count()
    products_count = Item.query.count()
    low_stock_count = InventoryItem.query.filter(
        InventoryItem.quantity <= InventoryItem.min_quantity
    ).count()

    # سعر الدولار
    usd_rate = None

    if requests:
        try:
            res = requests.get(
                "https://api.exchangerate.host/latest?base=USD&symbols=SYP",
                timeout=2  # مهم جداً حتى ما يعلّق الـ worker
            ).json()
            usd_rate = round(res["rates"]["SYP"])
        except Exception:
            usd_rate = None

    return jsonify({
        "ok": True,
        "customers_count": customers_count,
        "products_count": products_count,
        "low_stock_count": low_stock_count,
        "usd_rate": usd_rate,
        "last_activity": "لم يتم تسجيل نشاط بعد",
        "quote": "النجاح ليس ضربة حظ، بل نتيجة عمل مستمر وصبر طويل.",
        "tips": [
            "راجع مخزونك يوميًا لتجنب النقص المفاجئ.",
            "استخدم التصنيفات لتنظيم المنتجات بشكل أفضل.",
            "سجّل كل حركة مالية فور حدوثها.",
        ]
    })
