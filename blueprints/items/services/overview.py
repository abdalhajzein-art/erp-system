from models.items import Item
from extensions import db
from sqlalchemy import func
from models.purchase_orders import PurchaseOrder, PurchaseOrderItem
from models.suppliers import Supplier
from models.warehouses import Warehouse


def get_item_overview(item_id):

    # ============================
    # 1) بيانات الصنف الأساسية
    # ============================
    item = Item.query.get(item_id)
    if not item:
        return None

    base_info = {
        "id": item.id,
        "name": item.name,
        "code": item.code,
        "sku": item.sku,
        "type": item.type,
        "behavior": item.behavior,
        "base_unit": item.base_unit,
        "base_price": float(item.base_price or 0),
        "cost_price": float(item.cost_price or 0),
    }

    # ============================
    # 2) الإحصائيات
    # ============================
    total_quantity = (
        db.session.query(func.sum(PurchaseOrderItem.quantity))
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    total_amount = (
        db.session.query(func.sum(PurchaseOrderItem.total_price))
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    purchase_count = (
        db.session.query(func.count(PurchaseOrderItem.id))
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    avg_price = (
        db.session.query(func.avg(PurchaseOrderItem.unit_price))
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    last_price = (
        db.session.query(PurchaseOrderItem.unit_price)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc())
        .first()
    )
    last_price = float(last_price[0]) if last_price else 0

    # ============================
    # 3) المورد الأكثر توريدًا
    # ============================
    top_supplier = (
        db.session.query(
            Supplier.id,
            Supplier.name,
            func.count(PurchaseOrderItem.id).label("orders_count"),
        )
        .join(PurchaseOrder, PurchaseOrder.supplier_id == Supplier.id)
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .group_by(Supplier.id)
        .order_by(func.count(PurchaseOrderItem.id).desc())
        .first()
    )

    top_supplier = {
        "supplier_id": top_supplier.id,
        "supplier_name": top_supplier.name,
        "orders_count": int(top_supplier.orders_count),
    } if top_supplier else None

    # ============================
    # 4) المستودع الأكثر استقبالًا
    # ============================
    top_warehouse = (
        db.session.query(
            Warehouse.id,
            Warehouse.name,
            func.sum(PurchaseOrderItem.quantity).label("total_quantity"),
        )
        .join(PurchaseOrder, PurchaseOrder.warehouse_id == Warehouse.id)
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .group_by(Warehouse.id)
        .order_by(func.sum(PurchaseOrderItem.quantity).desc())
        .first()
    )

    top_warehouse = {
        "warehouse_id": top_warehouse.id,
        "warehouse_name": top_warehouse.name,
        "total_quantity": float(top_warehouse.total_quantity),
    } if top_warehouse else None

    # ============================
    # 5) دمج البيانات
    # ============================
    return {
        **base_info,
        "total_quantity": float(total_quantity),
        "total_amount": float(total_amount),
        "purchase_count": int(purchase_count),
        "avg_price": float(avg_price),
        "last_price": float(last_price),
        "top_supplier": top_supplier,
        "top_warehouse": top_warehouse,
    }