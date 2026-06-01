from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)
from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse

from flask_login import current_user
from extensions import db
from sqlalchemy import func, desc
from datetime import datetime, timedelta


# ============================================================
# Tenant Helper
# ============================================================
def _tenant_filter_po(query):
    """فلترة المشتريات حسب tenant."""
    try:
        tenant_id = current_user.tenant_id
        return query.filter(PurchaseOrder.tenant_id == tenant_id)
    except Exception:
        return query


# ============================================================
# Last Purchase Orders
# ============================================================
def get_item_last_orders(item_id, limit=10):
    q = (
        db.session.query(
            PurchaseOrder.id.label("po_id"),
            PurchaseOrder.po_number.label("po_number"),
            PurchaseOrder.order_date.label("order_date"),
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            PurchaseOrderItem.quantity.label("quantity"),
            PurchaseOrderItem.unit_price.label("unit_price"),
        )
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(limit)
    )

    q = _tenant_filter_po(q)
    rows = q.all()

    return [
        {
            "po_id": r.po_id,
            "po_number": r.po_number,
            "order_date": str(r.order_date),
            "supplier_id": r.supplier_id,
            "supplier_name": r.supplier_name,
            "quantity": float(r.quantity or 0),
            "unit_price": float(r.unit_price or 0),
        }
        for r in rows
    ]


# ============================================================
# Suppliers Linked to Item
# ============================================================
def get_item_suppliers(item_id, limit=20):
    q = (
        db.session.query(
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            func.count(PurchaseOrderItem.id).label("orders_count"),
            func.sum(PurchaseOrderItem.quantity).label("total_quantity"),
            func.sum(PurchaseOrderItem.total_price).label("total_amount"),
            func.avg(PurchaseOrderItem.unit_price).label("avg_unit_price"),
            func.max(PurchaseOrderItem.unit_price).label("last_unit_price"),
        )
        .join(PurchaseOrder, PurchaseOrder.supplier_id == Supplier.id)
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .group_by(Supplier.id)
        .order_by(desc("total_amount"))
        .limit(limit)
    )

    q = _tenant_filter_po(q)
    rows = q.all()

    return [
        {
            "supplier_id": r.supplier_id,
            "supplier_name": r.supplier_name,
            "orders_count": int(r.orders_count or 0),
            "total_quantity": float(r.total_quantity or 0),
            "total_amount": float(r.total_amount or 0),
            "avg_unit_price": float(r.avg_unit_price or 0),
            "last_unit_price": float(r.last_unit_price or 0),
        }
        for r in rows
    ]


# ============================================================
# Warehouses Linked to Item
# ============================================================
def get_item_warehouses(item_id, limit=20):
    q = (
        db.session.query(
            Warehouse.id.label("warehouse_id"),
            Warehouse.name.label("warehouse_name"),
            func.sum(PurchaseOrderItem.quantity).label("total_quantity"),
            func.sum(PurchaseOrderItem.total_price).label("total_amount"),
            func.count(PurchaseOrderItem.id).label("orders_count"),
        )
        .join(PurchaseOrder, PurchaseOrder.warehouse_id == Warehouse.id)
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .group_by(Warehouse.id)
        .order_by(desc("total_amount"))
        .limit(limit)
    )

    q = _tenant_filter_po(q)
    rows = q.all()

    return [
        {
            "warehouse_id": r.warehouse_id,
            "warehouse_name": r.warehouse_name,
            "total_quantity": float(r.total_quantity or 0),
            "total_amount": float(r.total_amount or 0),
            "orders_count": int(r.orders_count or 0),
        }
        for r in rows
    ]


# ============================================================
# Price History
# ============================================================
def get_item_prices(item_id, limit=20):
    q = (
        db.session.query(
            PurchaseOrder.order_date.label("order_date"),
            Supplier.name.label("supplier_name"),
            PurchaseOrderItem.unit_price.label("unit_price"),
        )
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(limit)
    )

    q = _tenant_filter_po(q)
    rows = q.all()

    return [
        {
            "order_date": str(r.order_date),
            "supplier_name": r.supplier_name,
            "unit_price": float(r.unit_price or 0),
        }
        for r in rows
    ]


# ============================================================
# Advanced Relations
# ============================================================
def get_item_advanced_relations(item_id):
    now = datetime.utcnow()

    # ----------------------------
    # Purchase Frequency
    # ----------------------------
    def count_in_period(days):
        since = now - timedelta(days=days)
        q = (
            db.session.query(func.count(PurchaseOrderItem.id))
            .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
            .filter(PurchaseOrderItem.item_id == item_id)
            .filter(PurchaseOrder.order_date >= since)
        )
        q = _tenant_filter_po(q)
        return q.scalar() or 0

    freq_30 = count_in_period(30)
    freq_90 = count_in_period(90)
    freq_365 = count_in_period(365)

    # ----------------------------
    # Price Trends
    # ----------------------------
    q = (
        db.session.query(PurchaseOrderItem.unit_price)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(3)
    )
    q = _tenant_filter_po(q)
    last_3_prices = q.all()

    avg_last_3 = (
        sum([float(p[0]) for p in last_3_prices]) / len(last_3_prices)
        if last_3_prices else 0
    )

    # ----------------------------
    # Min / Max Price
    # ----------------------------
    q_min = db.session.query(func.min(PurchaseOrderItem.unit_price)).filter(PurchaseOrderItem.item_id == item_id)
    q_min = _tenant_filter_po(q_min)
    min_price = q_min.scalar() or 0

    q_max = db.session.query(func.max(PurchaseOrderItem.unit_price)).filter(PurchaseOrderItem.item_id == item_id)
    q_max = _tenant_filter_po(q_max)
    max_price = q_max.scalar() or 0

    # ----------------------------
    # Average PO Value
    # ----------------------------
    q_avg = db.session.query(func.avg(PurchaseOrderItem.total_price)).filter(PurchaseOrderItem.item_id == item_id)
    q_avg = _tenant_filter_po(q_avg)
    avg_po_value = q_avg.scalar() or 0

    return {
        "purchase_frequency": {
            "last_30_days": int(freq_30),
            "last_90_days": int(freq_90),
            "last_365_days": int(freq_365),
        },
        "price_trends": {
            "avg_last_3_prices": float(avg_last_3),
        },
        "min_price": float(min_price),
        "max_price": float(max_price),
        "avg_po_value": float(avg_po_value),
    }