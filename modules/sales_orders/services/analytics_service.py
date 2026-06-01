from datetime import datetime
from modules.sales_orders.models.sales_orders_model import SalesOrder


def analyze_sales_order(order_id):
    """
    تحليل متقدم لأمر البيع:
    - تحليل الكميات
    - تحليل الأسعار
    - تحليل الزمن (منذ إنشاء الطلب)
    - تحليل الشحن (المشحون والمتبقي)
    """

    order = SalesOrder.query.get_or_404(order_id)
    items = list(order.items or [])

    # --------------------------------------------------------
    # Quantities
    # --------------------------------------------------------
    total_qty = sum(float(it.quantity or 0) for it in items)

    top_item = None
    if items:
        top_item_obj = max(items, key=lambda it: float(it.quantity or 0))
        top_item = {
            "item_id": top_item_obj.item_id,
            "name": top_item_obj.item.name if top_item_obj.item else "بدون اسم",
            "quantity": float(top_item_obj.quantity or 0),
        }

    # --------------------------------------------------------
    # Prices
    # --------------------------------------------------------
    unit_prices = [float(it.unit_price or 0) for it in items if (it.unit_price or 0) > 0]

    avg_unit_price = (sum(unit_prices) / len(unit_prices)) if unit_prices else 0
    max_unit_price = max(unit_prices) if unit_prices else 0
    min_unit_price = min(unit_prices) if unit_prices else 0

    # --------------------------------------------------------
    # Shipping Analysis
    # --------------------------------------------------------
    shipped_sum = sum(float(it.shipped_qty or 0) for it in items)
    ordered_sum = sum(float(it.quantity or 0) for it in items)
    remaining_to_ship = max(0, ordered_sum - shipped_sum)

    # --------------------------------------------------------
    # Time Analysis
    # --------------------------------------------------------
    today = datetime.utcnow().date()
    order_date = order.order_date.date() if order.order_date else None

    days_since_order = None
    if order_date:
        days_since_order = (today - order_date).days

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
        "shipping": {
            "ordered_sum": float(ordered_sum),
            "shipped_sum": float(shipped_sum),
            "remaining_to_ship": float(remaining_to_ship),
        },
        "time_analysis": {
            "order_date": order_date,
            "days_since_order": days_since_order,
        },
    }