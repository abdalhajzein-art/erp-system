from datetime import datetime
from extensions import db

from modules.sales_orders.models.sales_orders_model import (
    SalesOrder,
    SalesOrderItem,
)


# ------------------------------------------------------------
#  GENERATE SO NUMBER (اختياري)
# ------------------------------------------------------------

def generate_so_number():
    """
    توليد رقم أمر بيع بشكل متسلسل:
    SO-2026-00001
    """
    last_order = SalesOrder.query.order_by(SalesOrder.id.desc()).first()
    next_id = (last_order.id + 1) if last_order else 1
    year = datetime.utcnow().year
    return f"SO-{year}-{str(next_id).zfill(5)}"


# ------------------------------------------------------------
#  RECALCULATE TOTALS (SALES)
# ------------------------------------------------------------

def recalc_totals(order: SalesOrder):
    """
    حساب:
    - total_price لكل صنف
    - total_amount للطلب

    المرحلة 6: تُقرأ البنود من قاعدة البيانات بعد `flush` بدل مجموعة `order.items`
    المُحمّلة مسبقًا، لأن مجموعة العلاقة قد تكون قديمة (بند مضاف بالمعرّف مباشرةً
    أو بند محذوف لم يُنفَّذ حذفه بعد) فيُحسب الإجمالي خطأً.
    """
    db.session.flush()

    items = (
        SalesOrderItem.query
        .filter(SalesOrderItem.sales_order_id == order.id)
        .all()
    )

    total_amount = 0

    for item in items:
        qty = float(item.quantity or 0)
        price = float(item.unit_price or 0)

        item.total_price = qty * price
        total_amount += item.total_price

    order.total_amount = total_amount
    order.updated_at = datetime.utcnow()

    # ❗ لا نعمل commit هنا
    # commit يتم في الطبقة الأعلى (create/update/shipment)
