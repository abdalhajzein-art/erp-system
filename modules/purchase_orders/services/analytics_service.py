from datetime import datetime
from extensions import db

from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse
from modules.items.models.items_model import Item


# ============================================================
# 1) تحليل أمر شراء واحد
# ============================================================

def analyze_po(po: PurchaseOrder):
    items = list(po.items or [])

    total_qty = sum(float(it.quantity or 0) for it in items)

    top_item = None
    if items:
        top_item_obj = max(items, key=lambda it: float(it.quantity or 0))
        top_item = {
            "item_id": top_item_obj.item_id,
            "name": top_item_obj.item.name if top_item_obj.item else "بدون اسم",
            "quantity": float(top_item_obj.quantity or 0),
        }

    unit_prices = [float(it.unit_price or 0) for it in items if (it.unit_price or 0) > 0]

    avg_unit_price = (sum(unit_prices) / len(unit_prices)) if unit_prices else 0
    max_unit_price = max(unit_prices) if unit_prices else 0
    min_unit_price = min(unit_prices) if unit_prices else 0

    ordered_sum = sum(float(it.quantity or 0) for it in items)
    received_sum = sum(float(it.base_quantity or 0) for it in items)
    remaining_to_receive = max(0, ordered_sum - received_sum)

    today = datetime.utcnow().date()
    order_date = po.order_date.date() if po.order_date else None
    days_since_order = (today - order_date).days if order_date else None

    return {
        "quantities": {
            "total_quantity": float(total_qty),
            "top_item": top_item,
        },
        "prices": {
            "avg_unit_price": float(avg_unit_price),
            "max_unit_price": float(max_unit_price),
            "min_unit_price": float(min_unit_price),
        },
        "receiving": {
            "ordered_sum": float(ordered_sum),
            "received_sum": float(received_sum),
            "remaining_to_receive": float(remaining_to_receive),
        },
        "time_analysis": {
            "order_date": order_date,
            "days_since_order": days_since_order,
        },
    }


# ============================================================
# 2) تحليل مورد
# ============================================================

def analyze_supplier(supplier_id: int):
    pos = PurchaseOrder.query.filter_by(supplier_id=supplier_id).all()

    total_orders = len(pos)
    total_qty = sum(sum(float(it.quantity or 0) for it in po.items) for po in pos)
    total_value = sum(sum((it.quantity or 0) * (it.unit_price or 0) for it in po.items) for po in pos)

    return {
        "supplier_id": supplier_id,
        "total_orders": total_orders,
        "total_quantity": float(total_qty),
        "total_value": float(total_value),
    }


# ============================================================
# 3) تحليل مستودع
# ============================================================

def analyze_warehouse(warehouse_id: int):
    pos = PurchaseOrder.query.filter_by(warehouse_id=warehouse_id).all()

    total_orders = len(pos)
    total_qty = sum(sum(float(it.quantity or 0) for it in po.items) for po in pos)

    return {
        "warehouse_id": warehouse_id,
        "total_orders": total_orders,
        "total_quantity": float(total_qty),
    }


# ============================================================
# 4) تحليل فئة (Category)
# ============================================================

def analyze_category(category_id=None):
    # بما أنه ما عندك نظام فئات، نرجع تحليل بسيط
    items = Item.query.all()

    total_items = len(items)
    avg_price = sum((it.base_price or 0) for it in items) / total_items if total_items else 0

    return {
        "total_items": total_items,
        "avg_price": float(avg_price),
    }


# ============================================================
# 5) KPIs عامة
# ============================================================

def global_kpis():
    total_po = PurchaseOrder.query.count()
    total_suppliers = Supplier.query.count()
    total_warehouses = Warehouse.query.count()

    return {
        "total_purchase_orders": total_po,
        "total_suppliers": total_suppliers,
        "total_warehouses": total_warehouses,
    }