from extensions import db
from models.suppliers import Supplier
from models.purchase_orders import PurchaseOrder, PurchaseOrderItem
from models.items import Item
from models.warehouses import Warehouse
from sqlalchemy import func
from datetime import datetime, timedelta


# ============================================================
# LIST
# ============================================================

def list_suppliers():
    return Supplier.query.order_by(Supplier.id.desc()).all()


# ============================================================
# GET ONE
# ============================================================

def get_supplier(id):
    return Supplier.query.get_or_404(id)


# ============================================================
# CREATE
# ============================================================

def create_supplier(data):
    name = data.get("name", "").strip()
    if not name:
        raise ValueError("missing_name")

    supplier = Supplier(
        name=name,
        company=data.get("company") or None,
        phone=data.get("phone") or None,
        email=data.get("email") or None,
        address=data.get("address") or None,
        tax_number=data.get("tax_number") or None,
        notes=data.get("notes") or None,
    )

    db.session.add(supplier)
    db.session.commit()

    return supplier.id


# ============================================================
# UPDATE
# ============================================================

def update_supplier(id, data):
    supplier = Supplier.query.get_or_404(id)

    name = data.get("name", "").strip()
    if not name:
        raise ValueError("missing_name")

    supplier.name = name
    supplier.company = data.get("company") or None
    supplier.phone = data.get("phone") or None
    supplier.email = data.get("email") or None
    supplier.address = data.get("address") or None
    supplier.tax_number = data.get("tax_number") or None
    supplier.notes = data.get("notes") or None

    db.session.commit()
    return True


# ============================================================
# DELETE
# ============================================================

def delete_supplier(id):
    supplier = Supplier.query.get_or_404(id)
    db.session.delete(supplier)
    db.session.commit()
    return True


# ============================================================
# REPORT
# ============================================================

def get_suppliers_report(filters=None):

    name_filter = filters.get("name")
    company_filter = filters.get("company")
    phone_filter = filters.get("phone")

    query = Supplier.query

    if name_filter:
        query = query.filter(Supplier.name.ilike(f"%{name_filter}%"))

    if company_filter:
        query = query.filter(Supplier.company.ilike(f"%{company_filter}%"))

    if phone_filter:
        query = query.filter(Supplier.phone.ilike(f"%{phone_filter}%"))

    suppliers = query.order_by(Supplier.id.desc()).all()

    report = []

    for s in suppliers:
        report.append({
            "id": s.id,
            "name": s.name,
            "company": s.company,
            "phone": s.phone,
            "email": s.email,
            "address": s.address,
            "tax_number": s.tax_number,
            "notes": s.notes,
        })

    return report


# ============================================================
# LAST ORDERS
# ============================================================

def get_supplier_last_orders(supplier_id, limit=20):
    orders = (
        PurchaseOrder.query
        .filter_by(supplier_id=supplier_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(limit)
        .all()
    )

    return [{
        "id": o.id,
        "po_number": o.po_number,
        "order_date": o.order_date,
        "status": o.status,
        "grand_total": float(o.grand_total or 0),
        "warehouse": o.warehouse.name if o.warehouse else None
    } for o in orders]


# ============================================================
# TOP ITEMS
# ============================================================

def get_supplier_top_items(supplier_id, limit=20):
    rows = (
        db.session.query(
            Item.id,
            Item.name,
            func.sum(PurchaseOrderItem.quantity).label("total_qty"),
            func.sum(PurchaseOrderItem.total_price).label("total_amount"),
            func.max(PurchaseOrder.order_date).label("last_date"),
            func.avg(PurchaseOrderItem.unit_price).label("avg_price"),
            func.count(PurchaseOrderItem.id).label("purchase_count")
        )
        .join(PurchaseOrderItem, PurchaseOrderItem.item_id == Item.id)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .group_by(Item.id, Item.name)
        .order_by(func.sum(PurchaseOrderItem.total_price).desc())
        .limit(limit)
        .all()
    )

    return [{
        "item_id": r.id,
        "name": r.name,
        "total_qty": float(r.total_qty or 0),
        "total_amount": float(r.total_amount or 0),
        "avg_price": float(r.avg_price or 0),
        "purchase_count": int(r.purchase_count or 0),
        "last_date": r.last_date
    } for r in rows]


# ============================================================
# WAREHOUSES
# ============================================================

def get_supplier_warehouses(supplier_id):
    rows = (
        db.session.query(
            Warehouse.id,
            Warehouse.name,
            Warehouse.location,
            func.count(PurchaseOrder.id).label("po_count"),
            func.sum(PurchaseOrder.grand_total).label("total_amount"),
            func.avg(PurchaseOrder.grand_total).label("avg_order_value"),
            func.max(PurchaseOrder.order_date).label("last_date")
        )
        .join(PurchaseOrder, PurchaseOrder.warehouse_id == Warehouse.id)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .group_by(Warehouse.id, Warehouse.name, Warehouse.location)
        .order_by(func.sum(PurchaseOrder.grand_total).desc())
        .all()
    )

    return [{
        "warehouse_id": r.id,
        "name": r.name,
        "location": r.location,
        "po_count": r.po_count,
        "total_amount": float(r.total_amount or 0),
        "avg_order_value": float(r.avg_order_value or 0),
        "last_date": r.last_date
    } for r in rows]


# ============================================================
# OVERVIEW
# ============================================================

def get_supplier_overview(supplier_id):
    supplier = Supplier.query.get_or_404(supplier_id)

    total_purchases = (
        db.session.query(func.sum(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    po_count = (
        db.session.query(func.count(PurchaseOrder.id))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    avg_order_value = total_purchases / po_count if po_count > 0 else 0

    return {
        "id": supplier.id,
        "name": supplier.name,
        "company": supplier.company,
        "phone": supplier.phone,
        "email": supplier.email,
        "address": supplier.address,
        "tax_number": supplier.tax_number,
        "notes": supplier.notes,
        "total_purchases": float(total_purchases),
        "po_count": int(po_count),
        "avg_order_value": float(avg_order_value),
    }


# ============================================================
# SUPPLIER STATS — Relations 2.0
# ============================================================

def get_supplier_stats(supplier_id):
    total_purchases = (
        db.session.query(func.sum(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    po_count = (
        db.session.query(func.count(PurchaseOrder.id))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    avg_order_value = total_purchases / po_count if po_count > 0 else 0

    last_order_date = (
        db.session.query(func.max(PurchaseOrder.order_date))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    )

    unique_items = (
        db.session.query(func.count(func.distinct(PurchaseOrderItem.item_id)))
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    top_items = get_supplier_top_items(supplier_id, limit=1)
    top_item = top_items[0] if top_items else None

    warehouses = get_supplier_warehouses(supplier_id)
    top_warehouse = warehouses[0] if warehouses else None

    return {
        "total_purchases": float(total_purchases),
        "avg_order_value": float(avg_order_value),
        "orders_count": int(po_count),
        "last_order_date": last_order_date,
        "unique_items": int(unique_items),
        "top_item": top_item,
        "top_warehouse": top_warehouse
    }


# ============================================================
# ADVANCED RELATIONS — Relations 2.0
# ============================================================

def get_supplier_advanced_relations(supplier_id):
    now = datetime.utcnow()

    def count_in_period(days):
        since = now - timedelta(days=days)
        return (
            db.session.query(func.count(PurchaseOrder.id))
            .filter(PurchaseOrder.supplier_id == supplier_id)
            .filter(PurchaseOrder.order_date >= since)
            .scalar()
        ) or 0

    freq_30 = count_in_period(30)
    freq_90 = count_in_period(90)
    freq_365 = count_in_period(365)

    min_order = (
        db.session.query(func.min(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    max_order = (
        db.session.query(func.max(PurchaseOrder.grand_total))
        .filter(PurchaseOrder.supplier_id == supplier_id)
        .scalar()
    ) or 0

    last_3_orders = (
        db.session.query(PurchaseOrder.grand_total)
        .filter(PurchaseOrder.supplier_id == supplier_id)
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
# FULLVIEW 2.0 — Unified Supplier View
# ============================================================

def get_supplier_fullview(supplier_id):
    overview = get_supplier_overview(supplier_id)
    stats = get_supplier_stats(supplier_id)

    relations = {
        "last_orders": get_supplier_last_orders(supplier_id),
        "top_items": get_supplier_top_items(supplier_id),
        "warehouses": get_supplier_warehouses(supplier_id),
    }

    advanced = get_supplier_advanced_relations(supplier_id)

    return {
        "supplier_id": supplier_id,
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }