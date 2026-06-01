from extensions import db
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.inventory_model import InventoryItem
from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)
from modules.suppliers.models.suppliers_model import Supplier
from modules.items.models.items_model import Item
from sqlalchemy import func
from datetime import datetime, timedelta

from flask_login import current_user

# ============================================================
# List (مع فلترة المؤرشفة)
# ============================================================
def list_warehouses(page=1, per_page=20, show="active"):
    query = Warehouse.query

    if show == "active":
        query = query.filter_by(is_archived=False)
    elif show == "archived":
        query = query.filter_by(is_archived=True)
    elif show == "all":
        pass  # لا نفلتر شيء

    return query.order_by(Warehouse.id.desc()).paginate(page=page, per_page=per_page)

# ============================================================
# Create
# ============================================================
def create_warehouse(data):
    name = data.get("name")
    location = data.get("location")

    if not name:
        raise ValueError("missing_name")

    wh = Warehouse(
        name=name,
        location=location,
        tenant_id=current_user.tenant_id
    )

    db.session.add(wh)
    db.session.commit()

    return wh.id


# ============================================================
# Get One
# ============================================================
def get_warehouse(id):
    return Warehouse.query.get_or_404(id)



# ============================================================
# Update
# ============================================================
def update_warehouse(id, data):
    wh = Warehouse.query.get_or_404(id)

    wh.name = data.get("name", wh.name)
    wh.location = data.get("location", wh.location)

    db.session.commit()
    return True


# ============================================================
# Archive
# ============================================================
def archive_warehouse(id):
    wh = Warehouse.query.get_or_404(id)

    inv = InventoryItem.query.filter_by(warehouse_id=id).first()
    if inv and inv.quantity > 0:
        raise ValueError("لا يمكن أرشفة المستودع لأنه يحتوي على مخزون")

    wh.is_archived = True
    db.session.commit()
    return True


# ============================================================
# Restore
# ============================================================
def restore_warehouse(id):
    wh = Warehouse.query.get_or_404(id)

    wh.is_archived = False
    db.session.commit()
    return True


# ============================================================
# Delete Permanently
# ============================================================
def delete_warehouse_permanently(id):
    wh = Warehouse.query.get_or_404(id)

    if not wh.is_archived:
        raise ValueError("لا يمكن حذف مستودع غير مؤرشف. قم بأرشفته أولاً.")

    inv = InventoryItem.query.filter_by(warehouse_id=id).first()
    if inv and inv.quantity > 0:
        raise ValueError("لا يمكن حذف المستودع لأنه يحتوي على مخزون.")

    db.session.delete(wh)
    db.session.commit()
    return True


# ============================================================
# 🔥 Relations — Last Purchase Orders
# ============================================================
def get_warehouse_last_orders(warehouse_id, limit=20):
    rows = (
        db.session.query(
            PurchaseOrder.id,
            PurchaseOrder.po_number,
            PurchaseOrder.order_date,
            PurchaseOrder.status,
            PurchaseOrder.grand_total,
            Supplier.name.label("supplier_name")
        )
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "po_id": r.id,
            "po_number": r.po_number,
            "order_date": r.order_date,
            "status": r.status,
            "grand_total": float(r.grand_total or 0),
            "supplier": r.supplier_name
        }
        for r in rows
    ]


# ============================================================
# 🔥 Relations — Top Suppliers
# ============================================================
def get_warehouse_top_suppliers(warehouse_id, limit=10):
    rows = (
        db.session.query(
            Supplier.id,
            Supplier.name,
            func.count(PurchaseOrder.id).label("po_count"),
            func.sum(PurchaseOrder.grand_total).label("total_amount"),
            func.max(PurchaseOrder.order_date).label("last_date")
        )
        .join(PurchaseOrder, PurchaseOrder.supplier_id == Supplier.id)
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .group_by(Supplier.id, Supplier.name)
        .order_by(func.sum(PurchaseOrder.grand_total).desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "supplier_id": r.id,
            "name": r.name,
            "po_count": r.po_count,
            "total_amount": float(r.total_amount or 0),
            "last_date": r.last_date
        }
        for r in rows
    ]


# ============================================================
# 🔥 Relations — Top Items
# ============================================================
def get_warehouse_top_items(warehouse_id, limit=10):
    rows = (
        db.session.query(
            Item.id,
            Item.name,
            func.sum(PurchaseOrderItem.quantity).label("total_qty"),
            func.sum(PurchaseOrderItem.total_price).label("total_amount"),
            func.max(PurchaseOrder.order_date).label("last_date")
        )
        .join(PurchaseOrderItem, PurchaseOrderItem.item_id == Item.id)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .group_by(Item.id, Item.name)
        .order_by(func.sum(PurchaseOrderItem.total_price).desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "item_id": r.id,
            "name": r.name,
            "total_qty": float(r.total_qty or 0),
            "total_amount": float(r.total_amount or 0),
            "last_date": r.last_date
        }
        for r in rows
    ]


# ============================================================
# 🔥 Overview — بطاقة المستودع
# ============================================================
def get_warehouse_overview(warehouse_id):
    wh = Warehouse.query.get_or_404(warehouse_id)

    po_count = (
        db.session.query(func.count(PurchaseOrder.id))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    total_purchases = (
        db.session.query(func.sum(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    avg_order_value = total_purchases / po_count if po_count > 0 else 0

    last_po_date = (
        db.session.query(func.max(PurchaseOrder.order_date))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    )

    return {
        "id": wh.id,
        "name": wh.name,
        "location": wh.location,
        "po_count": int(po_count),
        "total_purchases": float(total_purchases),
        "avg_order_value": float(avg_order_value),
        "last_po_date": last_po_date
    }


# ============================================================
# 🔥 Warehouse Stats — Relations 2.0
# ============================================================
def get_warehouse_stats(warehouse_id):
    po_count = (
        db.session.query(func.count(PurchaseOrder.id))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    total_purchases = (
        db.session.query(func.sum(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    avg_order_value = total_purchases / po_count if po_count > 0 else 0

    suppliers_count = (
        db.session.query(func.count(func.distinct(PurchaseOrder.supplier_id)))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    items_count = (
        db.session.query(func.count(func.distinct(PurchaseOrderItem.item_id)))
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    # 🔥 نجلب top_items لنحسب total_qty
    top_items = get_warehouse_top_items(warehouse_id)
    total_qty = sum(float(it.get("total_qty") or 0) for it in top_items)

    top_suppliers = get_warehouse_top_suppliers(warehouse_id, limit=1)
    top_supplier = top_suppliers[0] if top_suppliers else None

    top_item = top_items[0] if top_items else None

    last_po_date = (
        db.session.query(func.max(PurchaseOrder.order_date))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    )

    return {
        "po_count": int(po_count),
        "total_purchases": float(total_purchases),
        "avg_order_value": float(avg_order_value),
        "suppliers_count": int(suppliers_count),
        "items_count": int(items_count),

        # 🔥 السطر السحري
        "total_qty": float(total_qty),

        "top_supplier": top_supplier,
        "top_item": top_item,
        "last_po_date": last_po_date
    }


# ============================================================
# 🔥 Advanced Relations — Relations 2.0
# ============================================================
def get_warehouse_advanced_relations(warehouse_id):
    now = datetime.utcnow()

    def count_in_period(days):
        since = now - timedelta(days=days)
        return (
            db.session.query(func.count(PurchaseOrder.id))
            .filter(PurchaseOrder.warehouse_id == warehouse_id)
            .filter(PurchaseOrder.order_date >= since)
            .scalar()
        ) or 0

    freq_30 = count_in_period(30)
    freq_90 = count_in_period(90)
    freq_365 = count_in_period(365)

    min_order = (
        db.session.query(func.min(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    max_order = (
        db.session.query(func.max(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .scalar()
    ) or 0

    last_3_orders = (
        db.session.query(PurchaseOrder.grand_total)
        .filter(PurchaseOrder.warehouse_id == warehouse_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(3)
        .all()
    )
    avg_last_3 = (
        sum([float(o[0]) for o in last_3_orders]) / len(last_3_orders)
        if last_3_orders else 0
    )

    return {
        "purchase_frequency": {
            "last_30_days": int(freq_30),
            "last_90_days": int(freq_90),
            "last_365_days": int(freq_365),
        },
        "min_order_value": float(min_order),
        "max_order_value": float(max_order),
        "avg_last_3_orders": float(avg_last_3),
    }


# ============================================================
# 🔥 FullView 2.0 — Unified Warehouse View
# ============================================================
def get_warehouse_fullview(warehouse_id):
    overview = get_warehouse_overview(warehouse_id)
    stats = get_warehouse_stats(warehouse_id)

    relations = {
        "last_orders": get_warehouse_last_orders(warehouse_id),
        "top_suppliers": get_warehouse_top_suppliers(warehouse_id),
        "top_items": get_warehouse_top_items(warehouse_id),
    }

    advanced = get_warehouse_advanced_relations(warehouse_id)

    return {
        "warehouse_id": warehouse_id,
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }