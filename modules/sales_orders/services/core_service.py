from datetime import datetime
from extensions import db

from modules.sales_orders.models.sales_orders_model import (
    SalesOrder,
    SalesOrderItem,
)

from .totals_service import recalc_totals


# ------------------------------------------------------------
#  INTERNAL: CHECK IF ORDER CAN BE EDITED (LAW ENFORCEMENT)
# ------------------------------------------------------------

def _is_order_locked(order: SalesOrder) -> bool:
    """
    أمر البيع يصبح مقفولاً في الحالات التالية:
    - إذا الحالة SHIPPED أو CANCELLED
    - إذا كل الكميات مشحونة (remaining_to_ship == 0)
    """
    if order.status in ["SHIPPED", "CANCELLED"]:
        return True

    if order.remaining_to_ship <= 0:
        return True

    return False


# ------------------------------------------------------------
#  CREATE SALES ORDER  (FIXED)
# ------------------------------------------------------------

def create_sales_order(data):
    """
    الواجهة ترسل:
    {
        "customer_id": 1,
        "warehouse_id": 2,
        "notes": "...",
        "order_date": "2025-01-01",
        "status": "DRAFT",
        "operational_data": {...},   # 🔥 جديد
        "items": [...]
    }
    """

    customer_id  = data.get("customer_id")
    warehouse_id = data.get("warehouse_id")

    if not customer_id or not warehouse_id:
        raise ValueError("customer_id and warehouse_id are required")

    # التاريخ
    date_str = data.get("order_date")
    order_date = datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.utcnow()

    # إنشاء الطلب
    order = SalesOrder(
        customer_id=customer_id,
        warehouse_id=warehouse_id,
        order_date=order_date,
        status=data.get("status") or "DRAFT",
        notes=data.get("notes"),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    # 🔥 NEW — خزن الحقول التشغيلية
    order.operational_data = data.get("operational_data") or {}

    db.session.add(order)
    db.session.flush()  # للحصول على order.id

    # العناصر
    items_payload = data.get("items") or []

    for it in items_payload:
        item_id = it.get("item_id")
        qty = float(it.get("quantity") or 0)
        price = float(it.get("unit_price") or 0)

        if not item_id or qty <= 0:
            raise ValueError("invalid_item")

        so_item = SalesOrderItem(
            sales_order_id=order.id,
            item_id=item_id,
            quantity=qty,
            unit_price=price,
            total_price=qty * price,
        )

        db.session.add(so_item)

    # المرحلة 6: إعادة حساب الإجماليات قبل الحفظ (كانت تُحسب بعد commit فلا تُخزَّن)
    recalc_totals(order)
    db.session.commit()

    return order.id


# ------------------------------------------------------------
#  UPDATE SALES ORDER  (FIXED)
# ------------------------------------------------------------

def update_sales_order(order_id, data):
    """
    الواجهة ترسل:
    {
        "customer_id": 1,
        "warehouse_id": 2,
        "notes": "...",
        "order_date": "...",
        "status": "...",
        "operational_data": {...}   # 🔥 جديد
    }
    """

    order = SalesOrder.query.get_or_404(order_id)

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    # التاريخ
    date_str = data.get("order_date")
    if date_str:
        order.order_date = datetime.strptime(date_str, "%Y-%m-%d")

    # الحقول الأساسية
    order.customer_id  = data.get("customer_id")  or order.customer_id
    order.warehouse_id = data.get("warehouse_id") or order.warehouse_id
    order.status       = data.get("status", order.status)
    order.notes        = data.get("notes", order.notes)
    order.updated_at   = datetime.utcnow()

    # 🔥 NEW — تحديث الحقول التشغيلية
    if "operational_data" in data:
        order.operational_data = data["operational_data"] or {}

    # المرحلة 6: إعادة حساب الإجماليات قبل الحفظ (كانت تُحسب بعد commit فلا تُخزَّن)
    recalc_totals(order)
    db.session.commit()

    return {"ok": True}


# ------------------------------------------------------------
#  DELETE SALES ORDER (DRAFT ONLY)  (FIXED)
# ------------------------------------------------------------

def delete_sales_order(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status != "DRAFT":
        return {"ok": False, "error": "cannot_delete_non_draft"}

    db.session.delete(order)
    db.session.commit()

    return {"ok": True}


# ------------------------------------------------------------
#  ADD ITEM TO SALES ORDER  (FIXED)
# ------------------------------------------------------------

def add_item_to_sales_order(order_id, data):
    order = SalesOrder.query.get_or_404(order_id)

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    qty   = float(data.get("quantity") or 0)
    price = float(data.get("unit_price") or 0)

    if qty <= 0:
        return {"ok": False, "error": "invalid_quantity"}

    item = SalesOrderItem(
        sales_order_id=order_id,
        item_id=data.get("item_id"),
        quantity=qty,
        unit_price=price,
        total_price=qty * price,
    )

    db.session.add(item)
    # المرحلة 6: إعادة حساب الإجماليات قبل الحفظ (كانت تُحسب بعد commit فلا تُخزَّن)
    recalc_totals(order)
    db.session.commit()

    return {"ok": True}


# ------------------------------------------------------------
#  UPDATE SALES ORDER ITEM  (FIXED)
# ------------------------------------------------------------

def update_sales_order_item(item_id, data):
    item = SalesOrderItem.query.get_or_404(item_id)
    order = item.sales_order

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    qty   = float(data.get("quantity") or item.quantity)
    price = float(data.get("unit_price") or item.unit_price)

    item.quantity    = qty
    item.unit_price  = price
    item.total_price = qty * price

    # المرحلة 6: إعادة حساب الإجماليات قبل الحفظ (كانت تُحسب بعد commit فلا تُخزَّن)
    recalc_totals(order)
    db.session.commit()

    return {"ok": True}


# ------------------------------------------------------------
#  DELETE SALES ORDER ITEM  (FIXED)
# ------------------------------------------------------------

def delete_sales_order_item(item_id):
    item = SalesOrderItem.query.get_or_404(item_id)
    order = item.sales_order

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    db.session.delete(item)
    # المرحلة 6: إعادة حساب الإجماليات قبل الحفظ (كانت تُحسب بعد commit فلا تُخزَّن)
    recalc_totals(order)
    db.session.commit()

    return {"ok": True}