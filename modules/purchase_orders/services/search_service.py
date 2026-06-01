from datetime import datetime, timedelta
from extensions import db

from modules.purchase_orders.models.purchase_order_model import PurchaseOrder, PurchaseOrderItem
from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse
from modules.items.models.items_model import Item


STATUS_LABELS = {
    "DRAFT": "مسودة",
    "APPROVED": "معتمد",
    "PARTIALLY_RECEIVED": "استلام جزئي",
    "RECEIVED": "مستلم بالكامل",
    "CANCELLED": "ملغى",
}


# ============================================================
#   SERIALIZER — Unified PO Format
# ============================================================
def serialize_po(o: PurchaseOrder):
    display_status = o.status

    if o.status == "APPROVED" and getattr(o, "remaining_to_receive", 0) > 0 and getattr(o, "received_sum", 0) > 0:
        display_status = "PARTIALLY_RECEIVED"

    if o.status == "RECEIVED":
        display_status = "RECEIVED"

    return {
        "id": o.id,
        "po_number": o.po_number,   # ← مهم جداً للـ JS
        "supplier_name": o.supplier.name if o.supplier else None,
        "warehouse_name": o.warehouse.name if o.warehouse else None,
        "status": o.status,
        "status_label": STATUS_LABELS.get(display_status, display_status),
        "total_amount": float(o.total_amount or 0),
        "date": o.order_date.strftime("%Y-%m-%d") if o.order_date else None,
    }


# ============================================================
#   MAIN SEARCH ENGINE — SMART VERSION
# ============================================================
def list_purchase_orders(filters=None):
    filters = filters or {}

    q = filters.get("q", "").strip()
    q_like = f"%{q}%" if q else None

    # --------------------------------------------------------
    # CASE 1 — No search
    # --------------------------------------------------------
    if not q:
        pos = PurchaseOrder.query.order_by(PurchaseOrder.id.desc()).all()

        return {
            "suppliers": [],
            "purchase_orders": [serialize_po(o) for o in pos],
            "orders": [serialize_po(o) for o in pos],
            "items": [],
            "warehouses": [],
            "intent": None,
            "stats": {
                "supplier_count": 0,
                "po_count": len(pos),
                "item_count": 0,
                "warehouse_count": 0,
            },
        }

    # --------------------------------------------------------
    # CASE 2 — Search mode
    # --------------------------------------------------------

    # 1) Suppliers
    matching_suppliers = Supplier.query.filter(
        (Supplier.name.ilike(q_like)) |
        (Supplier.phone.ilike(q_like))
    ).all()
    supplier_ids = [s.id for s in matching_suppliers]

    # 2) Warehouses
    matching_warehouses = Warehouse.query.filter(
        Warehouse.name.ilike(q_like)
    ).all()
    warehouse_ids = [w.id for w in matching_warehouses]

    # 3) Items → Purchase Orders
    matching_items_orders = (
        PurchaseOrderItem.query
        .join(Item, Item.id == PurchaseOrderItem.item_id)
        .filter(Item.name.ilike(q_like))
        .with_entities(PurchaseOrderItem.purchase_order_id)
        .all()
    )
    item_po_ids = [row[0] for row in matching_items_orders]

    # 4) Direct PO search (SMART)
    direct_po_query = PurchaseOrder.query.filter(
        (PurchaseOrder.notes.ilike(q_like)) |
        (PurchaseOrder.status.ilike(q_like)) |
        (PurchaseOrder.id.cast(db.String).ilike(q_like)) |
        (PurchaseOrder.po_number.ilike(q_like))  # ← البحث داخل رقم الطلب
    )
    direct_po_ids = [o.id for o in direct_po_query.all()]

    # Combine all PO IDs
    search_po_ids = set(direct_po_ids + item_po_ids)

    # Supplier → PO
    if supplier_ids:
        supplier_pos = (
            PurchaseOrder.query
            .filter(PurchaseOrder.supplier_id.in_(supplier_ids))
            .with_entities(PurchaseOrder.id)
            .all()
        )
        search_po_ids.update([row[0] for row in supplier_pos])

    # Warehouse → PO
    if warehouse_ids:
        warehouse_pos = (
            PurchaseOrder.query
            .filter(PurchaseOrder.warehouse_id.in_(warehouse_ids))
            .with_entities(PurchaseOrder.id)
            .all()
        )
        search_po_ids.update([row[0] for row in warehouse_pos])

    # Fetch all matched POs
    base_pos = (
        PurchaseOrder.query
        .filter(PurchaseOrder.id.in_(search_po_ids))
        .all()
    )

    final_pos = base_pos

    # --------------------------------------------------------
    # APPLY FILTERS
    # --------------------------------------------------------
    if filters.get("supplier"):
        final_pos = [o for o in final_pos if o.supplier_id == int(filters["supplier"])]

    if filters.get("warehouse"):
        final_pos = [o for o in final_pos if o.warehouse_id == int(filters["warehouse"])]

    if filters.get("status"):
        final_pos = [o for o in final_pos if o.status == filters["status"]]

    if filters.get("date_from"):
        df = datetime.strptime(filters["date_from"], "%Y-%m-%d")
        final_pos = [o for o in final_pos if o.order_date and o.order_date >= df]

    if filters.get("date_to"):
        dt = datetime.strptime(filters["date_to"], "%Y-%m-%d") + timedelta(days=1)
        final_pos = [o for o in final_pos if o.order_date and o.order_date < dt]

    if filters.get("total_min"):
        final_pos = [o for o in final_pos if (o.total_amount or 0) >= float(filters["total_min"])]

    if filters.get("total_max"):
        final_pos = [o for o in final_pos if (o.total_amount or 0) <= float(filters["total_max"])]

    # --------------------------------------------------------
    # GROUPING RESULTS
    # --------------------------------------------------------

    # Suppliers
    suppliers_result = []
    for s in matching_suppliers:
        orders = [o for o in final_pos if o.supplier_id == s.id]
        if not orders:
            continue

        suppliers_result.append({
            "id": s.id,
            "name": s.name,
            "company": getattr(s, "company", None),
            "phone": getattr(s, "phone", None),
            "orders": [serialize_po(o) for o in orders],
        })

    suppliers_result.sort(key=lambda x: len(x["orders"]), reverse=True)

    supplier_po_ids = {o["id"] for s in suppliers_result for o in s["orders"]}
    independent_pos = [serialize_po(o) for o in final_pos if o.id not in supplier_po_ids]

    # Items
    items_result = []
    matching_items = Item.query.filter(Item.name.ilike(q_like)).all()

    for it in matching_items:
        its_po_ids_rows = (
            PurchaseOrderItem.query
            .with_entities(PurchaseOrderItem.purchase_order_id)
            .filter(PurchaseOrderItem.item_id == it.id)
            .all()
        )
        its_po_ids = [row[0] for row in its_po_ids_rows]

        related_orders = [
            serialize_po(o)
            for o in final_pos
            if o.id in its_po_ids
        ]

        if not related_orders:
            continue

        items_result.append({
            "id": it.id,
            "name": it.name or it.code or "صنف بدون اسم",
            "code": it.code,
            "type": getattr(it, "type", None),
            "behavior": getattr(it, "behavior", None),
            "price": float(getattr(it, "base_cost", getattr(it, "base_price", 0)) or 0),
            "orders": related_orders,
        })

    # Warehouses
    warehouses_result = []
    for w in matching_warehouses:
        related_orders = [
            serialize_po(o)
            for o in final_pos
            if o.warehouse_id == w.id
        ]

        if not related_orders:
            continue

        warehouses_result.append({
            "id": w.id,
            "name": w.name,
            "location": getattr(w, "location", None),
            "orders": related_orders,
        })

    # --------------------------------------------------------
    # INTENT DETECTION
    # --------------------------------------------------------
    has_suppliers = len(suppliers_result) > 0
    has_pos = len(independent_pos) > 0
    has_items = len(items_result) > 0
    has_warehouses = len(warehouses_result) > 0

    if has_suppliers and not has_pos and not has_items and not has_warehouses:
        intent = "supplier"
    elif has_pos and not has_suppliers and not has_items and not has_warehouses:
        intent = "po"
    elif has_items and not has_suppliers and not has_pos and not has_warehouses:
        intent = "item"
    elif has_warehouses and not has_suppliers and not has_pos and not has_items:
        intent = "warehouse"
    else:
        intent = "mixed"

    # --------------------------------------------------------
    # STATS
    # --------------------------------------------------------
    stats = {
        "supplier_count": len(suppliers_result),
        "po_count": len(independent_pos) + sum(len(s["orders"]) for s in suppliers_result),
        "item_count": len(items_result),
        "warehouse_count": len(warehouses_result),
    }

    # --------------------------------------------------------
    # FINAL RESPONSE
    # --------------------------------------------------------
    return {
        "suppliers": suppliers_result,
        "purchase_orders": independent_pos,
        "orders": independent_pos,
        "items": items_result,
        "warehouses": warehouses_result,
        "intent": intent,
        "stats": stats,
    }


def search_purchase_orders(**kwargs):
    filters = {k: v for k, v in kwargs.items() if v not in (None, "", "null")}
    return list_purchase_orders(filters=filters)