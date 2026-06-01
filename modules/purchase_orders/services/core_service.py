from datetime import datetime
from extensions import db

from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)

from .totals_service import recalc_totals


# ------------------------------------------------------------
#  INTERNAL: CHECK IF ORDER CAN BE EDITED
# ------------------------------------------------------------

def _is_order_locked(order: PurchaseOrder) -> bool:
    """
    أمر الشراء يصبح مقفولاً في الحالات التالية:
    - إذا الحالة RECEIVED أو CANCELLED
    - إذا كل الكميات تم استلامها (remaining_to_receive == 0)
    """
    if order.status in ["RECEIVED", "CANCELLED"]:
        return True

    if hasattr(order, "remaining_to_receive"):
        if order.remaining_to_receive <= 0:
            return True

    return False


# ------------------------------------------------------------
#  GENERATE PO NUMBER (PO-YYYY-00001)
# ------------------------------------------------------------

def generate_po_number():
    year = datetime.utcnow().year

    last_po = (
        PurchaseOrder.query
        .filter(PurchaseOrder.po_number.like(f"PO-{year}-%"))
        .order_by(PurchaseOrder.id.desc())
        .first()
    )

    if last_po:
        last_seq = int(last_po.po_number.split("-")[-1])
        new_seq = last_seq + 1
    else:
        new_seq = 1

    seq_str = str(new_seq).zfill(5)
    return f"PO-{year}-{seq_str}"


# ------------------------------------------------------------
#  CREATE PURCHASE ORDER
# ------------------------------------------------------------

def create_purchase_order(data):

    order_data = data.get("order") or {}
    items_payload = data.get("items") or []

    supplier_id  = order_data.get("supplier_id")
    warehouse_id = order_data.get("warehouse_id")

    if not supplier_id or not warehouse_id:
        raise ValueError("supplier_id and warehouse_id are required")

    date_str = order_data.get("order_date")
    order_date = datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.utcnow()

    # 🔥 توليد رقم أمر الشراء
    po_number = generate_po_number()

    # -----------------------------
    # 2) إنشاء أمر الشراء
    # -----------------------------
    order = PurchaseOrder(
        po_number=po_number,
        supplier_id=supplier_id,
        warehouse_id=warehouse_id,
        order_date=order_date,
        status=order_data.get("status") or "draft",
        notes=order_data.get("notes"),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.session.add(order)
    db.session.flush()  # للحصول على order.id

    # -----------------------------
    # 3) إنشاء العناصر
    # -----------------------------
    for it in items_payload:
        item_id = it.get("item_id")
        qty     = float(it.get("quantity") or 0)
        price   = float(it.get("unit_price") or 0)

        if not item_id or qty <= 0:
            raise ValueError("invalid_item")

        po_item = PurchaseOrderItem(
            purchase_order_id=order.id,
            item_id=item_id,
            quantity=qty,
            unit_price=price,
            total_price=qty * price,
        )

        db.session.add(po_item)

    # -----------------------------
    # 4) حفظ + إعادة حساب الإجماليات
    # -----------------------------
    db.session.commit()
    recalc_totals(order)

    return order.id


# ------------------------------------------------------------
#  UPDATE PURCHASE ORDER
# ------------------------------------------------------------

def update_purchase_order(order_id, data):
    order = PurchaseOrder.query.get_or_404(order_id)

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    date_str = data.get("order_date")
    if date_str:
        order.order_date = datetime.strptime(date_str, "%Y-%m-%d")

    order.supplier_id  = data.get("supplier_id")  or order.supplier_id
    order.warehouse_id = data.get("warehouse_id") or order.warehouse_id
    order.status       = data.get("status", order.status)
    order.notes        = data.get("notes", order.notes)
    order.updated_at   = datetime.utcnow()

    db.session.commit()
    recalc_totals(order)

    return {"ok": True}


# ------------------------------------------------------------
#  DELETE PURCHASE ORDER (DRAFT ONLY)
# ------------------------------------------------------------

def delete_purchase_order(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status != "draft":
        return {"ok": False, "error": "cannot_delete_non_draft"}

    db.session.delete(order)
    db.session.commit()

    return {"ok": True}


# ------------------------------------------------------------
#  ADD ITEM TO PURCHASE ORDER
# ------------------------------------------------------------

def add_item_to_purchase_order(order_id, data):
    order = PurchaseOrder.query.get_or_404(order_id)

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    qty   = float(data.get("quantity") or 0)
    price = float(data.get("unit_price") or 0)

    if qty <= 0:
        return {"ok": False, "error": "invalid_quantity"}

    item = PurchaseOrderItem(
        purchase_order_id=order_id,
        item_id=data.get("item_id"),
        quantity=qty,
        unit_price=price,
        total_price=qty * price,
    )

    db.session.add(item)
    db.session.commit()
    recalc_totals(order)

    return {"ok": True}


# ------------------------------------------------------------
#  UPDATE PURCHASE ORDER ITEM
# ------------------------------------------------------------

def update_purchase_order_item(item_id, data):
    item = PurchaseOrderItem.query.get_or_404(item_id)
    order = item.purchase_order

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    qty   = float(data.get("quantity") or item.quantity)
    price = float(data.get("unit_price") or item.unit_price)

    item.quantity    = qty
    item.unit_price  = price
    item.total_price = qty * price

    db.session.commit()
    recalc_totals(order)

    return {"ok": True}


# ------------------------------------------------------------
#  DELETE PURCHASE ORDER ITEM
# ------------------------------------------------------------

def delete_purchase_order_item(item_id):
    item = PurchaseOrderItem.query.get_or_404(item_id)
    order = item.purchase_order

    if _is_order_locked(order):
        return {"ok": False, "error": "order_locked"}

    db.session.delete(item)
    db.session.commit()
    recalc_totals(order)

    return {"ok": True}