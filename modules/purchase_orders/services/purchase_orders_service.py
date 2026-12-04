from datetime import datetime
from extensions import db

from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)

from modules.purchase_orders.services.workflow_service import (
    approve_purchase_order,
    cancel_purchase_order,
    receive_purchase_order,
)

from modules.purchase_orders.services.totals_service import recalc_totals
from modules.purchase_orders.services.search_service import (
    list_purchase_orders,
    search_purchase_orders,
)

# ============================================================
#   PO NUMBER GENERATOR
# ============================================================

def generate_po_number():
    year = datetime.utcnow().year

    last_po = (
        PurchaseOrder.query
        .filter(PurchaseOrder.po_number.like(f"PO-{year}-%"))
        .order_by(PurchaseOrder.id.desc())
        .first()
    )

    if last_po:
        try:
            last_seq = int(last_po.po_number.split("-")[-1])
        except Exception:
            last_seq = 0
        new_seq = last_seq + 1
    else:
        new_seq = 1

    seq_str = str(new_seq).zfill(5)
    return f"PO-{year}-{seq_str}"


# ============================================================
#   LIST / GET
# ============================================================

def list_purchase_orders_for_api():
    return list_purchase_orders({})


def get_purchase_order(order_id):
    return PurchaseOrder.query.get_or_404(order_id)


# ============================================================
#   PAYLOAD EXTRACTOR
# ============================================================

def _extract_order_payload(data):
    if "order" in data:
        order = data.get("order") or {}
        order["created_by_id"] = data.get("created_by_id")   # ← أهم سطر
        return order, data.get("items") or []

    # في حال كان payload مسطّح
    data["created_by_id"] = data.get("created_by_id")
    return data, data.get("items") or []

# ============================================================
#   CREATE
# ============================================================

from flask_login import current_user

def create_purchase_order(data):
    order_data, items_data = _extract_order_payload(data)

    # order_date
    date_str = order_data.get("order_date")
    order_date = datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.utcnow()

    # Generate PO Number
    po_number = generate_po_number()

    # Create Order
    order = PurchaseOrder(
        tenant_id=current_user.tenant_id,          # ← أهم سطر
        po_number=po_number,
        po_type="STANDARD",
        supplier_id=order_data.get("supplier_id"),
        warehouse_id=order_data.get("warehouse_id"),
        notes=order_data.get("notes"),
        status="draft",
        total_amount=0,
        order_date=order_date,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        created_by_id=order_data.get("created_by_id"),
    )

    db.session.add(order)
    db.session.flush()

    # Add Items
    for row in items_data:
        quantity = float(row.get("quantity") or 0)
        unit_price = float(row.get("unit_price") or 0)

        db.session.add(PurchaseOrderItem(
            purchase_order_id=order.id,
            item_id=row.get("item_id"),
            quantity=quantity,
            unit_price=unit_price,
            total_price=quantity * unit_price,
        ))

    db.session.commit()

    # Recalculate totals (must pass object, not ID)
    recalc_totals(order)

    return order.id


# ============================================================
#   UPDATE
# ============================================================

def update_purchase_order(order_id, data):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status in ["received", "cancelled"]:
        return False

    order_data, items_data = _extract_order_payload(data)

    order.supplier_id = order_data.get("supplier_id", order.supplier_id)
    order.warehouse_id = order_data.get("warehouse_id", order.warehouse_id)
    order.notes = order_data.get("notes", order.notes)

    # order_date
    date_val = order_data.get("order_date")
    if date_val:
        try:
            order.order_date = datetime.strptime(date_val, "%Y-%m-%d")
        except Exception:
            pass

    order.updated_at = datetime.utcnow()

    # Items
    existing_items = {it.item_id: it for it in order.items}
    new_items = {row["item_id"]: row for row in items_data}

    # Update existing
    for item_id, row in new_items.items():
        if item_id in existing_items:
            it = existing_items[item_id]
            it.quantity = float(row.get("quantity") or it.quantity)
            it.unit_price = float(row.get("unit_price") or it.unit_price)
            it.total_price = it.quantity * it.unit_price
        else:
            db.session.add(PurchaseOrderItem(
                purchase_order_id=order.id,
                item_id=item_id,
                quantity=float(row.get("quantity") or 0),
                unit_price=float(row.get("unit_price") or 0),
                total_price=float(row.get("quantity") or 0) * float(row.get("unit_price") or 0),
            ))

    # Delete removed items
    for item_id, it in existing_items.items():
        if item_id not in new_items:
            if float(getattr(it, "received_qty", 0)) > 0:
                return False
            db.session.delete(it)

    db.session.commit()

    # Recalculate totals
    recalc_totals(order)

    return True


# ============================================================
#   DELETE
# ============================================================

def delete_purchase_order(order_id):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status in ["received", "cancelled"]:
        return False

    db.session.delete(order)
    db.session.commit()
    return True


# ============================================================
#   ITEMS
# ============================================================

def add_item_to_order(order_id, data):
    order = PurchaseOrder.query.get_or_404(order_id)

    if order.status != "draft":
        return False

    quantity = float(data.get("quantity") or 0)
    unit_price = float(data.get("unit_price") or 0)

    db.session.add(PurchaseOrderItem(
        purchase_order_id=order_id,
        item_id=data.get("item_id"),
        quantity=quantity,
        unit_price=unit_price,
        total_price=quantity * unit_price,
    ))

    db.session.commit()

    recalc_totals(order)
    return True


def update_order_item(item_id, data):
    item = PurchaseOrderItem.query.get_or_404(item_id)
    order = item.purchase_order

    if order.status != "draft":
        return False

    quantity = float(data.get("quantity") or 0)
    unit_price = float(data.get("unit_price") or 0)

    item.quantity = quantity
    item.unit_price = unit_price
    item.total_price = quantity * unit_price

    db.session.commit()

    recalc_totals(order)
    return True


def delete_order_item(item_id):
    item = PurchaseOrderItem.query.get_or_404(item_id)
    order = item.purchase_order

    if order.status != "draft":
        return False

    if float(getattr(item, "received_qty", 0)) > 0:
        return False

    db.session.delete(item)
    db.session.commit()

    recalc_totals(order)
    return True


# ============================================================
#   WORKFLOW
# ============================================================

def approve_order(order_id):
    return bool(approve_purchase_order(order_id).get("ok"))


def cancel_order(order_id):
    return bool(cancel_purchase_order(order_id).get("ok"))


def receive_order(order_id):
    return bool(receive_purchase_order(order_id))


# ============================================================
#   API COMPATIBILITY
# ============================================================

add_purchase_order_item = add_item_to_order
update_purchase_order_item = update_order_item
delete_purchase_order_item = delete_order_item

approve_purchase_order_api = approve_order
cancel_purchase_order_api = cancel_order
receive_purchase_order_api = receive_order