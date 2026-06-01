from extensions import db
from sqlalchemy import func, desc
from datetime import datetime

from flask_login import current_user

from modules.items.models.items_model import (
    Item,
    ItemUnit,
    ItemAttribute
)

from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)
from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse


# ============================================================
# Tenant Helper
# ============================================================
def _tenant_filter(query):
    try:
        tenant_id = current_user.tenant_id
        return query.filter(Item.tenant_id == tenant_id)
    except Exception:
        return query


# ============================================================
# FullView (SaaS‑Ready)
# ============================================================
def get_item_fullview(item_id):

    # ------------------------------------------------------------
    # 1) Item + Stats
    # ------------------------------------------------------------
    q = (
        db.session.query(
            Item.id.label("id"),
            Item.name.label("name"),
            Item.code.label("code"),
            Item.type.label("type"),
            Item.behavior.label("behavior"),
            Item.base_price.label("base_price"),
            Item.cost_price.label("cost_price"),
            Item.status.label("status"),

            Item.has_weight.label("has_weight"),
            Item.has_volume.label("has_volume"),
            Item.is_composite.label("is_composite"),
            Item.is_expirable.label("is_expirable"),
            Item.is_batch_tracked.label("is_batch_tracked"),
            Item.is_serial_tracked.label("is_serial_tracked"),

            Item.net_weight.label("net_weight"),
            Item.gross_weight.label("gross_weight"),
            Item.volume.label("volume"),
            Item.length.label("length"),
            Item.width.label("width"),
            Item.height.label("height"),

            Item.created_at.label("created_at"),
            Item.updated_at.label("updated_at"),

            func.sum(PurchaseOrderItem.quantity).label("total_quantity"),
            func.sum(PurchaseOrderItem.total_price).label("total_amount"),
            func.count(PurchaseOrderItem.id).label("purchase_count"),
            func.avg(PurchaseOrderItem.unit_price).label("avg_price"),
            func.min(PurchaseOrderItem.unit_price).label("min_price"),
            func.max(PurchaseOrderItem.unit_price).label("max_price"),

            func.count(func.distinct(PurchaseOrder.supplier_id)).label("suppliers_count"),
            func.count(func.distinct(PurchaseOrder.warehouse_id)).label("warehouses_count"),
        )
        .outerjoin(PurchaseOrderItem, PurchaseOrderItem.item_id == Item.id)
        .outerjoin(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(Item.id == item_id)
        .group_by(Item.id)
    )

    q = _tenant_filter(q)
    stats_row = q.first()

    if not stats_row:
        return None

    # ------------------------------------------------------------
    # 2) Units
    # ------------------------------------------------------------
    units = [
        {
            "id": u.id,
            "name": u.name,
            "factor": u.factor
        }
        for u in ItemUnit.query.filter_by(item_id=item_id).all()
    ]

    # ------------------------------------------------------------
    # 3) Attributes
    # ------------------------------------------------------------
    attributes = [
        {
            "id": a.id,
            "key": a.key,
            "value": a.value,
            "type": a.type
        }
        for a in ItemAttribute.query.filter_by(item_id=item_id).all()
    ]

    # ------------------------------------------------------------
    # 4) Relations — Suppliers
    # ------------------------------------------------------------
    suppliers_rows = (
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
        .limit(20)
        .all()
    )

    # ------------------------------------------------------------
    # 5) Relations — Warehouses
    # ------------------------------------------------------------
    warehouses_rows = (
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
        .limit(20)
        .all()
    )

    # ------------------------------------------------------------
    # 6) Last Orders
    # ------------------------------------------------------------
    last_orders_rows = (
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
        .limit(10)
        .all()
    )

    # ------------------------------------------------------------
    # 7) Prices History
    # ------------------------------------------------------------
    prices_rows = (
        db.session.query(
            PurchaseOrder.order_date.label("order_date"),
            Supplier.name.label("supplier_name"),
            PurchaseOrderItem.unit_price.label("unit_price"),
        )
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc())
        .limit(20)
        .all()
    )

    # ------------------------------------------------------------
    # 8) Advanced Stats
    # ------------------------------------------------------------
    advanced_row = (
        db.session.query(
            func.count(PurchaseOrderItem.id).label("total_orders"),
            func.avg(PurchaseOrderItem.total_price).label("avg_po_value"),
        )
        .filter(PurchaseOrderItem.item_id == item_id)
        .first()
    )

    # ------------------------------------------------------------
    # 9) Timeline
    # ------------------------------------------------------------
    timeline = [
        {"date": str(stats_row.created_at), "event": "تم إنشاء العنصر"},
        {"date": str(stats_row.updated_at), "event": "آخر تعديل"},
    ]

    # ------------------------------------------------------------
    # Final Unified Response (SaaS‑Ready)
    # ------------------------------------------------------------
    return {
        "id": item_id,

        "overview": {
            "id": stats_row.id,
            "name": stats_row.name,
            "code": stats_row.code,
            "type": stats_row.type,
            "behavior": stats_row.behavior,
            "status": stats_row.status,

            "base_price": float(stats_row.base_price or 0),
            "cost_price": float(stats_row.cost_price or 0),

            "has_weight": stats_row.has_weight,
            "has_volume": stats_row.has_volume,
            "is_composite": stats_row.is_composite,
            "is_expirable": stats_row.is_expirable,
            "is_batch_tracked": stats_row.is_batch_tracked,
            "is_serial_tracked": stats_row.is_serial_tracked,

            "net_weight": stats_row.net_weight,
            "gross_weight": stats_row.gross_weight,
            "volume": stats_row.volume,
            "length": stats_row.length,
            "width": stats_row.width,
            "height": stats_row.height,

            "created_at": str(stats_row.created_at),
            "updated_at": str(stats_row.updated_at),

            "total_quantity": float(stats_row.total_quantity or 0),
            "total_amount": float(stats_row.total_amount or 0),
            "purchase_count": int(stats_row.purchase_count or 0),
            "avg_price": float(stats_row.avg_price or 0),
            "min_price": float(stats_row.min_price or 0),
            "max_price": float(stats_row.max_price or 0),

            "suppliers_count": int(stats_row.suppliers_count or 0),
            "warehouses_count": int(stats_row.warehouses_count or 0),
        },

        "units": units,
        "attributes": attributes,
        "timeline": timeline,

        "relations": {
            "suppliers": [
                {
                    "supplier_id": r.supplier_id,
                    "supplier_name": r.supplier_name,
                    "orders_count": int(r.orders_count or 0),
                    "total_quantity": float(r.total_quantity or 0),
                    "total_amount": float(r.total_amount or 0),
                    "avg_unit_price": float(r.avg_unit_price or 0),
                    "last_unit_price": float(r.last_unit_price or 0),
                }
                for r in suppliers_rows
            ],
            "warehouses": [
                {
                    "warehouse_id": r.warehouse_id,
                    "warehouse_name": r.warehouse_name,
                    "total_quantity": float(r.total_quantity or 0),
                    "total_amount": float(r.total_amount or 0),
                    "orders_count": int(r.orders_count or 0),
                }
                for r in warehouses_rows
            ],
            "last_orders": [
                {
                    "po_id": r.po_id,
                    "po_number": r.po_number,
                    "order_date": str(r.order_date),
                    "supplier_id": r.supplier_id,
                    "supplier_name": r.supplier_name,
                    "quantity": float(r.quantity or 0),
                    "unit_price": float(r.unit_price or 0),
                }
                for r in last_orders_rows
            ],
            "prices": [
                {
                    "order_date": str(r.order_date),
                    "supplier_name": r.supplier_name,
                    "unit_price": float(r.unit_price or 0),
                }
                for r in prices_rows
            ],
        },

        "advanced": {
            "avg_po_value": float(advanced_row.avg_po_value or 0),
            "total_orders": int(advanced_row.total_orders or 0),
        },
    }