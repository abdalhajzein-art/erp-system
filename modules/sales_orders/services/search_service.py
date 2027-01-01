from datetime import datetime, timedelta
from extensions import db

from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem
from modules.customers.models.customers_model import Customer
from modules.warehouses.models.warehouses_model import Warehouse
from modules.items.models.items_model import Item
from modules.sales_orders.models.sales_order_file import SalesOrderFile


STATUS_LABELS = {
    "DRAFT": "مسودة",
    "APPROVED": "معتمد",
    "PARTIALLY_SHIPPED": "شحن جزئي",
    "SHIPPED": "مشحون بالكامل",
    "CANCELLED": "ملغى",
}


def _apply_order_filters(orders, filters):
    if filters.get("customer"):
        customer_id = int(filters["customer"])
        orders = [order for order in orders if order.customer_id == customer_id]

    if filters.get("warehouse"):
        warehouse_id = int(filters["warehouse"])
        orders = [order for order in orders if order.warehouse_id == warehouse_id]

    if filters.get("status"):
        status = filters["status"].lower()
        orders = [order for order in orders if (order.status or "").lower() == status]

    if filters.get("date_from"):
        date_from = datetime.strptime(filters["date_from"], "%Y-%m-%d")
        orders = [order for order in orders if order.order_date and order.order_date >= date_from]

    if filters.get("date_to"):
        date_to = datetime.strptime(filters["date_to"], "%Y-%m-%d") + timedelta(days=1)
        orders = [order for order in orders if order.order_date and order.order_date < date_to]

    if filters.get("total_min") not in (None, ""):
        total_min = float(filters["total_min"])
        orders = [order for order in orders if (order.total_amount or 0) >= total_min]

    if filters.get("total_max") not in (None, ""):
        total_max = float(filters["total_max"])
        orders = [order for order in orders if (order.total_amount or 0) <= total_max]

    has_files = filters.get("has_files")
    if has_files in ("yes", "no"):
        order_ids = {order.id for order in orders}
        file_order_ids = set()
        if order_ids:
            file_order_ids = {
                row[0]
                for row in SalesOrderFile.query
                .filter(
                    SalesOrderFile.is_deleted.is_(False),
                    SalesOrderFile.sales_order_id.in_(order_ids),
                )
                .with_entities(SalesOrderFile.sales_order_id)
                .all()
            }
        orders = [
            order for order in orders
            if (order.id in file_order_ids) == (has_files == "yes")
        ]

    return orders


def serialize_so(o: SalesOrder):
    display_status = o.status

    if o.status == "APPROVED" and o.remaining_to_ship > 0 and o.shipped_sum > 0:
        display_status = "PARTIALLY_SHIPPED"

    if o.status == "SHIPPED":
        display_status = "SHIPPED"

    return {
        "id": o.id,
        "customer_name": o.customer.name if o.customer else None,
        "warehouse_name": o.warehouse.name if o.warehouse else None,
        "status": o.status,
        "status_label": STATUS_LABELS.get(display_status, display_status),
        "total_amount": float(o.total_amount or 0),
        "date": o.order_date.strftime("%Y-%m-%d") if o.order_date else None,
    }


def list_sales_orders(filters=None):
    filters = filters or {}

    q = filters.get("q", "").strip()
    q_like = f"%{q}%" if q else None

    # --------------------------------------------------------
    # CASE 1 — No search
    # --------------------------------------------------------
    if not q:
        sos = SalesOrder.query.order_by(SalesOrder.id.desc()).all()
        sos = _apply_order_filters(sos, filters)

        return {
            "customers": [],
            "sales_orders": [serialize_so(o) for o in sos],
            "items": [],
            "warehouses": [],
            "intent": None,
            "stats": {
                "customer_count": 0,
                "so_count": len(sos),
                "item_count": 0,
                "warehouse_count": 0,
            },
        }

    # --------------------------------------------------------
    # CASE 2 — Search mode
    # --------------------------------------------------------

    # Customers
    matching_customers = Customer.query.filter(
        (Customer.name.ilike(q_like)) |
        (Customer.phone.ilike(q_like))
    ).all()
    customer_ids = [c.id for c in matching_customers]

    # Warehouses
    matching_warehouses = Warehouse.query.filter(
        Warehouse.name.ilike(q_like)
    ).all()
    warehouse_ids = [w.id for w in matching_warehouses]

    # Items → SO IDs (كل أوامر البيع التي تحتوي أصنافًا مطابقة للبحث)
    matching_items_orders = (
        SalesOrderItem.query
        .join(Item, Item.id == SalesOrderItem.item_id)
        .filter(Item.name.ilike(q_like))
        .with_entities(SalesOrderItem.sales_order_id)
        .all()
    )
    item_so_ids = [row[0] for row in matching_items_orders]

    # Direct SO search
    direct_so_query = SalesOrder.query.filter(
        (SalesOrder.notes.ilike(q_like)) |
        (SalesOrder.status.ilike(q_like)) |
        (SalesOrder.id.cast(db.String).ilike(q_like))
    )
    direct_so_ids = [o.id for o in direct_so_query.all()]

    # Merge all SO IDs
    search_so_ids = set(direct_so_ids + item_so_ids)

    # Customer → SO
    if customer_ids:
        customer_sos = (
            SalesOrder.query
            .filter(SalesOrder.customer_id.in_(customer_ids))
            .with_entities(SalesOrder.id)
            .all()
        )
        search_so_ids.update([row[0] for row in customer_sos])

    # Warehouse → SO
    if warehouse_ids:
        warehouse_sos = (
            SalesOrder.query
            .filter(SalesOrder.warehouse_id.in_(warehouse_ids))
            .with_entities(SalesOrder.id)
            .all()
        )
        search_so_ids.update([row[0] for row in warehouse_sos])

    # Base SO list
    base_sos = (
        SalesOrder.query
        .filter(SalesOrder.id.in_(search_so_ids))
        .all()
    )

    # --------------------------------------------------------
    # Apply filters
    # --------------------------------------------------------
    final_sos = _apply_order_filters(base_sos, filters)

    # --------------------------------------------------------
    # Build results
    # --------------------------------------------------------

    # Customers — ONLY if they have matching orders
    customers_result = []
    for c in matching_customers:
        orders = [o for o in final_sos if o.customer_id == c.id]
        if not orders:
            continue

        customers_result.append({
            "id": c.id,
            "name": c.name,
            "company": getattr(c, "company", None),
            "phone": getattr(c, "phone", None),
            "orders": [serialize_so(o) for o in orders],
        })

    customers_result.sort(key=lambda x: len(x["orders"]), reverse=True)

    # Independent SOs (غير مرتبطة بعميل في قائمة customers_result)
    customer_so_ids = {o["id"] for c in customers_result for o in c["orders"]}
    independent_sos = [serialize_so(o) for o in final_sos if o.id not in customer_so_ids]

    # Items — ONLY if they have matching orders
    items_result = []
    matching_items = Item.query.filter(Item.name.ilike(q_like)).all()

    for it in matching_items:
        # أوامر البيع التي تحتوي هذا الصنف تحديدًا
        its_so_ids_rows = (
            SalesOrderItem.query
            .with_entities(SalesOrderItem.sales_order_id)
            .filter(SalesOrderItem.item_id == it.id)
            .all()
        )
        its_so_ids = [row[0] for row in its_so_ids_rows]

        related_orders = [
            serialize_so(o)
            for o in final_sos
            if o.id in its_so_ids
        ]

        if not related_orders:
            continue

        items_result.append({
            "id": it.id,
            "name": it.name or it.code or "صنف بدون اسم",
            "code": it.code,
            "type": getattr(it, "type", None),
            "behavior": getattr(it, "behavior", None),
            "price": float(getattr(it, "base_price", 0) or 0),
            "orders": related_orders,
        })

    # Warehouses — ONLY if they have matching orders
    warehouses_result = []
    for w in matching_warehouses:
        related_orders = [
            serialize_so(o)
            for o in final_sos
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

    # Intent detection
    has_customers = len(customers_result) > 0
    has_sos = len(independent_sos) > 0
    has_items = len(items_result) > 0
    has_warehouses = len(warehouses_result) > 0

    if has_customers and not has_sos and not has_items and not has_warehouses:
        intent = "customer"
    elif has_sos and not has_customers and not has_items and not has_warehouses:
        intent = "so"
    elif has_items and not has_customers and not has_sos and not has_warehouses:
        intent = "item"
    elif has_warehouses and not has_customers and not has_sos and not has_items:
        intent = "warehouse"
    else:
        intent = "mixed"

    # Stats
    stats = {
        "customer_count": len(customers_result),
        "so_count": len(independent_sos) + sum(len(c["orders"]) for c in customers_result),
        "item_count": len(items_result),
        "warehouse_count": len(warehouses_result),
    }

    return {
        "customers": customers_result,
        "sales_orders": independent_sos,
        "items": items_result,
        "warehouses": warehouses_result,
        "intent": intent,
        "stats": stats,
    }