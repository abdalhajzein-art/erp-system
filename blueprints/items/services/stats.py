from extensions import db
from sqlalchemy import func
from models.purchase_orders import PurchaseOrder, PurchaseOrderItem


# ============================================================
# Item Statistics (Basic Stats)
# ============================================================
def get_item_stats(item_id):
    # عدد مرات شراء الصنف
    purchase_count = (
        db.session.query(func.count(PurchaseOrderItem.id))
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    # إجمالي الكمية المشتراة
    total_quantity = (
        db.session.query(func.sum(PurchaseOrderItem.quantity))
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    # متوسط سعر الشراء
    avg_price = (
        db.session.query(func.avg(PurchaseOrderItem.unit_price))
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    # آخر سعر شراء
    last_price = (
        db.session.query(PurchaseOrderItem.unit_price)
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .order_by(PurchaseOrder.order_date.desc())
        .first()
    )
    last_price = float(last_price[0]) if last_price else 0

    # عدد الموردين الذين اشترينا منهم هذا الصنف
    suppliers_count = (
        db.session.query(func.count(func.distinct(PurchaseOrder.supplier_id)))
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    # عدد المستودعات التي دخل إليها هذا الصنف
    warehouses_count = (
        db.session.query(func.count(func.distinct(PurchaseOrder.warehouse_id)))
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .filter(PurchaseOrderItem.item_id == item_id)
        .scalar()
    ) or 0

    return {
        "purchase_count": int(purchase_count),
        "total_quantity": float(total_quantity),
        "avg_price": float(avg_price),
        "last_price": float(last_price),
        "suppliers_count": int(suppliers_count),
        "warehouses_count": int(warehouses_count),
    }