from modules.items.models.items_model import Item
from extensions import db
from sqlalchemy import func
from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)
from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse
from flask_login import current_user


def safe_float(value):
    try:
        return float(value or 0)
    except Exception:
        return 0.0


def safe_int(value):
    try:
        return int(value or 0)
    except Exception:
        return 0


def safe_str(value):
    return str(value) if value is not None else ""


# ============================================================
# Tenant Helpers
# ============================================================

def _tenant_filter_item(query):
    try:
        tenant_id = current_user.tenant_id
        return query.filter(Item.tenant_id == tenant_id)
    except Exception:
        return query


def _tenant_filter_po(query):
    try:
        tenant_id = current_user.tenant_id
        return query.filter(PurchaseOrder.tenant_id == tenant_id)
    except Exception:
        return query


# ============================================================
# Overview
# ============================================================

def get_item_overview(item_id):

    # ----------------------------
    # 1) Basic Item Info
    # ----------------------------
    item_q = Item.query.filter(Item.id == item_id)
    item_q = _tenant_filter_item(item_q)
    item = item_q.first()

    if not item:
        return None

    base_info = {
        "id": item.id,
        "name": item.name or "",
        "normalized_name": item.normalized_name or "",
        "code": item.code or "",
        "type": item.type or "",
        "behavior": item.behavior or "",

        "has_weight": bool(item.has_weight),
        "has_volume": bool(item.has_volume),
        "is_composite": bool(item.is_composite),
        "is_expirable": bool(item.is_expirable),
        "is_batch_tracked": bool(item.is_batch_tracked),
        "is_serial_tracked": bool(item.is_serial_tracked),

        "base_price": safe_float(item.base_price),
        "cost_price": safe_float(item.cost_price),

        "status": item.status or "active",

        "created_at": safe_str(item.created_at),
        "updated_at": safe_str(item.updated_at),
    }

    # ----------------------------
    # 2) Stats (tenant‑aware)
    # ----------------------------
    base_po_q = (
        db.session.query(PurchaseOrderItem)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrderItem.item_id == item_id)
    )
    base_po_q = _tenant_filter_po(base_po_q)

    total_quantity = safe_float(
        base_po_q.with_entities(func.sum(PurchaseOrderItem.quantity)).scalar()
    )

    total_amount = safe_float(
        base_po_q.with_entities(func.sum(PurchaseOrderItem.total_price)).scalar()
    )

    purchase_count = safe_int(
        base_po_q.with_entities(func.count(PurchaseOrderItem.id)).scalar()
    )

    avg_price = safe_float(
        base_po_q.with_entities(func.avg(PurchaseOrderItem.unit_price)).scalar()
    )

    min_price = safe_float(
        base_po_q.with_entities(func.min(PurchaseOrderItem.unit_price)).scalar()
    )

    max_price = safe_float(
        base_po_q.with_entities(func.max(PurchaseOrderItem.unit_price)).scalar()
    )

    last_price_row = (
        base_po_q.with_entities(PurchaseOrderItem.unit_price, PurchaseOrder.order_date)
        .order_by(PurchaseOrder.order_date.desc())
        .first()
    )
    last_price = safe_float(last_price_row[0] if last_price_row else 0)

    # ----------------------------
    # 3) Top Supplier (tenant‑aware)
    # ----------------------------
    top_supplier_q = (
        db.session.query(
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            func.count(PurchaseOrderItem.id).label("orders_count"),
        )
        .join(PurchaseOrder, PurchaseOrder.supplier_id == Supplier.id)
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
    )
    top_supplier_q = _tenant_filter_po(top_supplier_q)

    top_supplier_row = (
        top_supplier_q
        .group_by(Supplier.id)
        .order_by(func.count(PurchaseOrderItem.id).desc())
        .first()
    )

    top_supplier = (
        {
            "supplier_id": top_supplier_row.supplier_id,
            "supplier_name": top_supplier_row.supplier_name,
            "orders_count": safe_int(top_supplier_row.orders_count),
        }
        if top_supplier_row
        else {}
    )

    # ----------------------------
    # 4) Top Warehouse (tenant‑aware)
    # ----------------------------
    top_warehouse_q = (
        db.session.query(
            Warehouse.id.label("warehouse_id"),
            Warehouse.name.label("warehouse_name"),
            func.sum(PurchaseOrderItem.quantity).label("total_quantity"),
        )
        .join(PurchaseOrder, PurchaseOrder.warehouse_id == Warehouse.id)
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
    )
    top_warehouse_q = _tenant_filter_po(top_warehouse_q)

    top_warehouse_row = (
        top_warehouse_q
        .group_by(Warehouse.id)
        .order_by(func.sum(PurchaseOrderItem.quantity).desc())
        .first()
    )

    top_warehouse = (
        {
            "warehouse_id": top_warehouse_row.warehouse_id,
            "warehouse_name": top_warehouse_row.warehouse_name,
            "total_quantity": safe_float(top_warehouse_row.total_quantity),
        }
        if top_warehouse_row
        else {}
    )

    # ----------------------------
    # 5) Units
    # ----------------------------
    units = [
        {
            "id": u.id,
            "name": u.name or "",
            "factor": safe_float(u.factor),
        }
        for u in (item.units or [])
    ]

    # ----------------------------
    # 6) Attributes
    # ----------------------------
    attributes = [
        {
            "key": a.key or "",
            "value": a.value or "",
            "type": a.type or "text",
        }
        for a in (item.attributes or [])
    ]

    # ----------------------------
    # 7) Final Combined Overview
    # ----------------------------
    return {
        **base_info,
        "total_quantity": total_quantity,
        "total_amount": total_amount,
        "purchase_count": purchase_count,
        "avg_price": avg_price,
        "min_price": min_price,
        "max_price": max_price,
        "last_price": last_price,
        "top_supplier": top_supplier,
        "top_warehouse": top_warehouse,
        "units": units,
        "attributes": attributes,
    }