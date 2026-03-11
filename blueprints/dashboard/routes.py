from flask import Blueprint, render_template, Response, stream_with_context
from utils.auth_middleware import login_required

# استيراد الموديلات
from models.customers import Customer
from models.suppliers import Supplier
from models.items import Item
from models.inventory import InventoryItem

# ⭐ استيراد دفتر القيود المالي الجديد
from models.financial_transaction import FinancialTransaction

from extensions import db

# استيرادات خاصة بـ SSE
import time
import json

# ⭐ تصحيح الخطأ هنا
bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


# ============================
#   الصفحة الرئيسية للوحة التحكم
# ============================
@bp.route("/")
@login_required
def index():

    # الإحصائيات الأساسية
    customers_count = Customer.query.count()
    suppliers_count = Supplier.query.count()

    # المنتجات الحالية فقط (active)
    items_count = Item.query.filter_by(status="active").count()

    inventory_items = InventoryItem.query.count()

    # قيمة المخزون
    inventory_value = db.session.query(
        db.func.sum(InventoryItem.on_hand * Item.base_price)
    ).join(Item, Item.id == InventoryItem.item_id).scalar() or 0

    # ⭐ آخر العمليات المالية من دفتر القيود الجديد
    recent_transactions = FinancialTransaction.query.order_by(
        FinancialTransaction.id.desc()
    ).limit(10).all()

    return render_template(
        "dashboard/dashboard.html",
        customers_count=customers_count,
        suppliers_count=suppliers_count,
        items_count=items_count,
        inventory_items=inventory_items,
        inventory_value=inventory_value,
        recent_transactions=recent_transactions
    )


# ============================
#   API: KPIs (عدادات حيّة)
# ============================
@bp.route("/api/kpis")
@login_required
def api_kpis():
    return {
        "customers": Customer.query.count(),
        "suppliers": Supplier.query.count(),

        # المنتجات الحالية فقط
        "items": Item.query.filter_by(status="active").count(),

        "inventory": InventoryItem.query.count(),
        "value": db.session.query(
            db.func.sum(InventoryItem.on_hand * Item.base_price)
        ).join(Item, Item.id == InventoryItem.item_id).scalar() or 0
    }


# ============================
#   SSE: بث حي للـ KPIs
# ============================
@bp.route("/stream/kpis")
@login_required
def stream_kpis():

    def event_stream():
        last_payload = None

        while True:
            # تجهيز البيانات الحالية
            payload = {
                "customers": Customer.query.count(),
                "suppliers": Supplier.query.count(),
                "items": Item.query.filter_by(status="active").count(),
                "inventory": InventoryItem.query.count(),
                "value": db.session.query(
                    db.func.sum(InventoryItem.on_hand * Item.base_price)
                ).join(Item, Item.id == InventoryItem.item_id).scalar() or 0
            }

            data_str = json.dumps(payload)

            # إرسال البيانات فقط إذا تغيّرت
            if data_str != last_payload:
                last_payload = data_str
                yield f"data: {data_str}\n\n"

            time.sleep(2)

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream"
    )