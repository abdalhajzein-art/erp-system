from datetime import datetime
from extensions import db

from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem
from modules.sales_orders.models.sales_order_file import SalesOrderFile
from modules.sales_orders.models.sales_order_timeline import SalesOrderTimeline

from modules.customers.models.customers_model import Customer
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse

from modules.sales_orders.models.sales_return_model import SalesReturnHeader, SalesReturnLine

from modules.sales_orders.services.approval_chain_service import (
    get_approval_chain,
    get_current_step,
    is_chain_completed,
)

# ============================================================
#   DETAILS (Unified + JSON Safe)
# ============================================================

def get_sales_order_details(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    # ------------------------------------------------------------
    # Customer
    # ------------------------------------------------------------
    customer = None
    if order.customer:
        customer = {
            "id": order.customer.id,
            "name": order.customer.name,
            "company": getattr(order.customer, "company", None),
            "phone": getattr(order.customer, "phone", None),
            "sector": getattr(order.customer, "sector", None),
        }

    # ------------------------------------------------------------
    # Warehouse
    # ------------------------------------------------------------
    warehouse = None
    if order.warehouse:
        warehouse = {
            "id": order.warehouse.id,
            "name": order.warehouse.name,
            "location": getattr(order.warehouse, "location", None),
        }

    # ------------------------------------------------------------
    # Items
    # ------------------------------------------------------------
    items = []
    for it in order.items:
        items.append({
            "id": it.id,
            "item_id": it.item_id,
            "name": it.item.name if it.item else None,
            "unit_price": float(it.unit_price or 0),
            "quantity": float(it.quantity or 0),
            "total_price": float(it.total_price or 0),
            "shipped_qty": float(it.shipped_qty or 0),
            "remaining_qty": float(it.remaining_qty or 0),
        })

    # ------------------------------------------------------------
    # Files
    # ------------------------------------------------------------
    files = [
        {
            "id": f.id,
            "filename": f.filename,
            "url": f.url,
            "size": f.size,
            "file_type": f.file_type,
            "category": f.category,
            "tags": f.tags,
            "uploaded_by": f.uploaded_by,
            "uploaded_ip": f.uploaded_ip,
            "uploaded_device": f.uploaded_device,
            "note": f.note,
            "uploaded_at": f.uploaded_at,
        }
        for f in SalesOrderFile.query.filter_by(sales_order_id=order_id, is_deleted=False).all()
    ]

    # ------------------------------------------------------------
    # Timeline
    # ------------------------------------------------------------
    timeline = [
        {
            "id": t.id,
            "action": t.action,
            "note": t.note,
            "user": t.user,
            "ip": t.ip,
            "device": t.device,
            "tags": t.tags,
            "created_at": t.created_at,
        }
        for t in SalesOrderTimeline.query.filter_by(sales_order_id=order_id)
        .order_by(SalesOrderTimeline.created_at.asc())
        .all()
    ]

# ------------------------------------------------------------
    # Delivery Summary (FIXED)
    # ------------------------------------------------------------
    total_ordered = sum(float(it.quantity or 0) for it in order.items)

    total_shipped = sum(
        sum(float(ln.quantity or 0) for ln in sh.lines)
        for sh in (order.shipments or [])
    )

    remaining_to_ship = total_ordered - total_shipped

# ------------------------------------------------------------
    # Shipments (SAFE)
    # ------------------------------------------------------------
    shipments = []
    for sh in (order.shipments or []):
        lines = list(sh.lines or [])

        # شحنة بدون سطور → لا تكسر الواجهة
        if not lines:
            shipments.append({
                "id": sh.id,
                "status": sh.status,
                "note": sh.note,
                "created_at": sh.created_at,
                "confirmed_at": sh.confirmed_at,
                "item_name": "-",
                "qty": 0.0,
                "lines": [],
            })
            continue

        shipments.append({
            "id": sh.id,
            "status": sh.status,
            "note": sh.note,
            "created_at": sh.created_at,
            "confirmed_at": sh.confirmed_at,

            # لم نعد نستخدم first_line — لأن الفرونت سيقرأ من lines[]
            "item_name": None,
            "qty": None,

            "lines": [
                {
                    "id": ln.id,
                    "item_id": ln.item_id,
                    "item_name": ln.item.name if getattr(ln, "item", None) else "غير معروف",
                    "qty": float(getattr(ln, "quantity", 0) or 0),
                    "unit_price": float(getattr(ln, "unit_price", 0) or 0),
                }
                for ln in lines
            ]
        })

    delivery = {
        "total_ordered": total_ordered,
        "total_shipped": total_shipped,
        "remaining_to_ship": remaining_to_ship,
        "status": (order.status or "").lower(),
        "progress": (total_shipped / total_ordered) if total_ordered > 0 else 0,
        "shipments": shipments,
    }

    # ------------------------------------------------------------
    # Order Data
    # ------------------------------------------------------------
    order_data = {
        "id": order.id,
        "status": (order.status or "").lower(),
        "status_sub": order.status_sub,
        "approval_status": order.approval_status,
        "order_date": order.order_date.strftime("%Y-%m-%d") if order.order_date else "",
        "notes": order.notes,
        "total_amount": float(order.total_amount or 0),
        "created_at": order.created_at,
        "updated_at": order.updated_at,
        "customer": customer,
        "warehouse": warehouse,
        "delivery": delivery,
        "remaining_to_ship": remaining_to_ship,
    }

    return {
        "order": order_data,
        "items": items,
        "files": files,
        "timeline": timeline,
        "delivery": delivery,
        "delivery_lines": [],
    }


# ============================================================
#   EXTRA
# ============================================================

def get_sales_order_extra(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    return {
        "shipped_sum": float(order.shipped_sum),
        "remaining_to_ship": float(order.remaining_to_ship),
        "items_count": len(order.items or []),
        "total_amount": float(order.total_amount or 0),
    }


# ============================================================
#   STATS
# ============================================================

def get_sales_order_stats(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    total_items = len(order.items or [])
    total_qty = sum(float(it.quantity or 0) for it in order.items)
    total_shipped = sum(float(it.shipped_qty or 0) for it in order.items)
    total_remaining = sum(float(it.remaining_qty or 0) for it in order.items)

    return {
        "total_items": total_items,
        "total_qty": float(total_qty),
        "total_shipped": float(total_shipped),
        "total_remaining": float(total_remaining),
        "total_amount": float(order.total_amount or 0),
    }


# ============================================================
#   FULLVIEW — ITEM (Inside Sales Orders)
# ============================================================

def get_item_fullview_sales(item_id):
    item = Item.query.get_or_404(item_id)

    lines = (
        SalesOrderItem.query
        .join(SalesOrder, SalesOrderItem.sales_order_id == SalesOrder.id)
        .filter(SalesOrderItem.item_id == item_id)
        .order_by(SalesOrder.order_date.desc().nullslast())
        .all()
    )

    so_ids = {ln.sales_order_id for ln in lines}
    sos = (
        SalesOrder.query
        .filter(SalesOrder.id.in_(so_ids))
        .order_by(SalesOrder.order_date.desc().nullslast())
        .all()
    )

    sales_count = len(sos)
    total_quantity = sum(float(ln.quantity or 0) for ln in lines)
    total_amount = sum(float(ln.total_price or 0) for ln in lines)

    prices = [float(ln.unit_price or 0) for ln in lines if (ln.unit_price or 0) > 0]
    avg_price = (sum(prices) / len(prices)) if prices else 0
    max_price = max(prices) if prices else 0
    min_price = min(prices) if prices else 0

    customers_ids = {so.customer_id for so in sos if so.customer_id}
    warehouses_ids = {so.warehouse_id for so in sos if so.warehouse_id}

    overview = {
        "id": item.id,
        "name": item.name,
        "code": getattr(item, "code", None),
        "base_price": float(getattr(item, "base_price", 0) or 0),
        "cost_price": float(getattr(item, "cost_price", 0) or 0),
        "type": getattr(item, "type", None),
        "behavior": getattr(item, "behavior", None),
        "status": getattr(item, "status", None),
        "sales_count": sales_count,
        "total_quantity": float(total_quantity),
        "total_amount": float(total_amount),
        "avg_price": float(avg_price),
        "max_price": float(max_price),
        "min_price": float(min_price),
        "customers_count": len(customers_ids),
        "warehouses_count": len(warehouses_ids),
    }

    stats = overview.copy()

    last_orders = []
    for ln in lines[:20]:
        so = next((s for s in sos if s.id == ln.sales_order_id), None)
        if not so:
            continue
        last_orders.append({
            "so_id": so.id,
            "order_date": so.order_date.strftime("%Y-%m-%d") if so.order_date else None,
            "unit_price": float(ln.unit_price or 0),
            "quantity": float(ln.quantity or 0),
            "total_price": float(ln.total_price or 0),
            "customer_name": so.customer.name if so.customer else None,
            "warehouse_name": so.warehouse.name if so.warehouse else None,
        })

    customers_map = {}
    for ln in lines:
        so = next((s for s in sos if s.id == ln.sales_order_id), None)
        if not so or not so.customer:
            continue
        cid = so.customer.id
        if cid not in customers_map:
            customers_map[cid] = {
                "customer_id": cid,
                "customer_name": so.customer.name,
                "orders_count": 0,
                "last_unit_price": None,
                "last_order_date": None,
            }
        entry = customers_map[cid]
        entry["orders_count"] += 1
        if not entry["last_order_date"] or (so.order_date and so.order_date > entry["last_order_date"]):
            entry["last_order_date"] = so.order_date
            entry["last_unit_price"] = float(ln.unit_price or 0)

    customers_rel = [
        {
            "customer_id": v["customer_id"],
            "customer_name": v["customer_name"],
            "orders_count": v["orders_count"],
            "last_unit_price": v["last_unit_price"],
            "last_order_date": v["last_order_date"].strftime("%Y-%m-%d") if v["last_order_date"] else None,
        }
        for v in customers_map.values()
    ]

    warehouses_map = {}
    for ln in lines:
        so = next((s for s in sos if s.id == ln.sales_order_id), None)
        if not so or not so.warehouse:
            continue
        wid = so.warehouse.id
        if wid not in warehouses_map:
            warehouses_map[wid] = {
                "warehouse_id": wid,
                "warehouse_name": so.warehouse.name,
                "total_quantity": 0.0,
                "total_amount": 0.0,
            }
        entry = warehouses_map[wid]
        entry["total_quantity"] += float(ln.quantity or 0)
        entry["total_amount"] += float(ln.total_price or 0)

    warehouses_rel = [
        {
            "warehouse_id": v["warehouse_id"],
            "warehouse_name": v["warehouse_name"],
            "total_quantity": float(v["total_quantity"]),
            "total_amount": float(v["total_amount"]),
        }
        for v in warehouses_map.values()
    ]

    prices_history = [
        {
            "so_id": ln.sales_order_id,
            "order_date": next(
                (s.order_date.strftime("%Y-%m-%d") for s in sos if s.id == ln.sales_order_id and s.order_date),
                None
            ),
            "unit_price": float(ln.unit_price or 0),
            "quantity": float(ln.quantity or 0),
            "total_price": float(ln.total_price or 0),
        }
        for ln in lines
    ]

    total_orders = sales_count
    avg_so_value = (total_amount / total_orders) if total_orders else 0

    advanced = {
        "avg_so_value": float(avg_so_value),
        "total_orders": int(total_orders),
    }

    relations = {
        "last_orders": last_orders,
        "customers": customers_rel,
        "warehouses": warehouses_rel,
    }

    return {
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "prices": prices_history,
        "advanced": advanced,
    }


# ============================================================
#   FULLVIEW — CUSTOMER (FINAL VERSION FOR SMART CARD)
# ============================================================

def get_customer_fullview_sales(customer_id):
    customer = Customer.query.get_or_404(customer_id)

    sos = (
        SalesOrder.query
        .filter(SalesOrder.customer_id == customer_id)
        .order_by(SalesOrder.order_date.desc().nullslast())
        .all()
    )

    so_ids = [so.id for so in sos]
    lines = (
        SalesOrderItem.query
        .filter(SalesOrderItem.sales_order_id.in_(so_ids))
        .all()
    )

    total_orders = len(sos)
    total_amount = sum(float(so.total_amount or 0) for so in sos)
    total_items_qty = sum(float(ln.quantity or 0) for ln in lines)

    prices = [float(ln.unit_price or 0) for ln in lines if (ln.unit_price or 0) > 0]
    avg_price = (sum(prices) / len(prices)) if prices else 0
    max_price = max(prices) if prices else 0
    min_price = min(prices) if prices else 0

    items_map = {}
    for ln in lines:
        if not ln.item:
            continue
        iid = ln.item.id
        if iid not in items_map:
            items_map[iid] = {
                "item_id": iid,
                "name": ln.item.name,
                "total_qty": 0.0,
                "total_amount": 0.0,
                "orders_count": 0,
            }
        entry = items_map[iid]
        entry["total_qty"] += float(ln.quantity or 0)
        entry["total_amount"] += float(ln.total_price or 0)
        entry["orders_count"] += 1

    top_items = [
        {
            "item_id": v["item_id"],
            "name": v["name"],
            "total_qty": float(v["total_qty"]),
            "total_amount": float(v["total_amount"]),
            "orders_count": v["orders_count"],
        }
        for v in items_map.values()
    ]

    warehouses_map = {}
    for so in sos:
        if not so.warehouse:
            continue
        wid = so.warehouse.id
        if wid not in warehouses_map:
            warehouses_map[wid] = {
                "warehouse_id": wid,
                "warehouse_name": so.warehouse.name,
                "so_count": 0,
                "total_amount": 0.0,
            }
        entry = warehouses_map[wid]
        entry["so_count"] += 1
        entry["total_amount"] += float(so.total_amount or 0)

    warehouses_rel = [
        {
            "warehouse_id": v["warehouse_id"],
            "warehouse_name": v["warehouse_name"],
            "so_count": v["so_count"],
            "total_amount": float(v["total_amount"]),
        }
        for v in warehouses_map.values()
    ]

    last_orders = [
        {
            "so_id": so.id,
            "order_date": so.order_date.strftime("%Y-%m-%d") if so.order_date else None,
            "total_amount": float(so.total_amount or 0),
            "warehouse_name": so.warehouse.name if so.warehouse else None,
        }
        for so in sos[:20]
    ]

    orders = [
        {
            "so_number": so.id,
            "order_date": so.order_date.strftime("%Y-%m-%d") if so.order_date else None,
            "total_amount": float(so.total_amount or 0),
            "warehouse_name": so.warehouse.name if so.warehouse else None,
        }
        for so in sos
    ]

    overview = {
        "id": customer.id,
        "name": customer.name,
        "company": getattr(customer, "company", None),
        "phone": getattr(customer, "phone", None),
        "sector": getattr(customer, "sector", None),
        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "avg_price": float(avg_price),
        "max_price": float(max_price),
        "min_price": float(min_price),
    }

    stats = {
        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "avg_price": float(avg_price),
        "max_price": float(max_price),
        "min_price": float(min_price),
        "items_count": len(items_map),
        "warehouses_count": len(warehouses_map),
    }

    advanced = {
        "avg_so_value": float((total_amount / total_orders) if total_orders else 0),
        "total_orders": int(total_orders),
    }

    relations = {
        "last_orders": last_orders,
        "top_items": top_items,
        "warehouses": warehouses_rel,
    }

    return {
        "id": overview["id"],
        "name": overview["name"],
        "company": overview["company"],
        "phone": overview["phone"],
        "sector": overview["sector"],
        "orders": orders,
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }


# ============================================================
#   FULLVIEW — WAREHOUSE (Inside Sales Orders)
# ============================================================

def get_warehouse_fullview_sales(warehouse_id):
    warehouse = Warehouse.query.get_or_404(warehouse_id)

    sos = (
        SalesOrder.query
        .filter(SalesOrder.warehouse_id == warehouse_id)
        .order_by(SalesOrder.order_date.desc().nullslast())
        .all()
    )

    so_ids = [so.id for so in sos]
    lines = (
        SalesOrderItem.query
        .filter(SalesOrderItem.sales_order_id.in_(so_ids))
        .all()
    )

    total_orders = len(sos)
    total_amount = sum(float(so.total_amount or 0) for so in sos)
    total_items_qty = sum(float(ln.quantity or 0) for ln in lines)

    customers_map = {}
    for so in sos:
        if not so.customer:
            continue

        cid = so.customer.id

        if cid not in customers_map:
            customers_map[cid] = {
                "customer_id": cid,
                "customer_name": so.customer.name,
                "so_count": 0,
                "total_amount": 0.0,
                "last_date": None,
            }

        entry = customers_map[cid]

        entry["so_count"] += 1
        entry["total_amount"] += float(so.total_amount or 0)

        if not entry["last_date"] or (so.order_date and so.order_date > entry["last_date"]):
            entry["last_date"] = so.order_date

    top_customers = [
        {
            "customer_id": v["customer_id"],
            "customer_name": v["customer_name"],
            "so_count": v["so_count"],
            "total_amount": float(v["total_amount"]),
            "last_date": v["last_date"].strftime("%Y-%m-%d") if v["last_date"] else None,
        }
        for v in customers_map.values()
    ]

    items_map = {}
    for ln in lines:
        if not ln.item:
            continue

        iid = ln.item.id

        if iid not in items_map:
            items_map[iid] = {
                "item_id": iid,
                "name": ln.item.name,
                "total_qty": 0.0,
                "total_amount": 0.0,
                "so_count": 0,
            }

        entry = items_map[iid]

        entry["total_qty"] += float(ln.quantity or 0)
        entry["total_amount"] += float(ln.total_price or 0)
        entry["so_count"] += 1

    top_items = [
        {
            "item_id": v["item_id"],
            "name": v["name"],
            "total_qty": float(v["total_qty"]),
            "total_amount": float(v["total_amount"]),
            "so_count": v["so_count"],
        }
        for v in items_map.values()
    ]

    last_orders = [
        {
            "so_id": so.id,
            "order_date": so.order_date.strftime("%Y-%m-%d") if so.order_date else None,
            "total_amount": float(so.total_amount or 0),
            "customer_name": so.customer.name if so.customer else None,
        }
        for so in sos[:20]
    ]

    overview = {
        "id": warehouse.id,
        "name": warehouse.name,
        "location": getattr(warehouse, "location", None),
        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "customers_count": len(customers_map),
        "items_count": len(items_map),
    }

    stats = {
        "total_orders": total_orders,
        "total_amount": float(total_amount),
        "total_items_qty": float(total_items_qty),
        "total_qty": float(total_items_qty),
        "customers_count": len(customers_map),
        "items_count": len(items_map),
    }

    advanced = {
        "avg_so_value": float((total_amount / total_orders) if total_orders else 0),
        "total_orders": int(total_orders),
    }

    relations = {
        "last_orders": last_orders,
        "top_customers": top_customers,
        "top_items": top_items,
    }

    return {
        "overview": overview,
        "stats": stats,
        "relations": relations,
        "advanced": advanced,
    }


# ============================================================
#   FULLVIEW — SALES ORDER (FINAL CLEAN VERSION)
#   FIXED PERMISSIONS — OWNER + SALES MANAGER
# ============================================================

from modules.sales_orders.services.approval_chain_service import get_approval_chain
from flask_login import current_user

def get_sales_order_full(order_id):

    def to_iso(dt):
        return dt.isoformat() if dt else None

    # ============================
    # الأساسيات
    # ============================
    details = get_sales_order_details(order_id)
    extra   = get_sales_order_extra(order_id)
    stats   = get_sales_order_stats(order_id)

    order          = details["order"]
    items          = details["items"]
    files          = details["files"]
    timeline       = details["timeline"]
    delivery       = details["delivery"]
    delivery_lines = details.get("delivery_lines", [])

    # ============================
    # دمج التواريخ داخل order
    # ============================
    so = SalesOrder.query.get_or_404(order_id)

    order["submitted_at"] = to_iso(so.submitted_at)
    order["approved_at"]  = to_iso(so.approved_at)
    order["rejected_at"]  = to_iso(so.rejected_at)
    order["closed_at"]    = to_iso(so.closed_at)
    order["reopened_at"]  = to_iso(so.reopened_at)

    order["rejection_reason"] = so.rejection_reason
    order["close_reason"]     = so.close_reason

    order["created_at"] = to_iso(order.get("created_at"))
    order["updated_at"] = to_iso(order.get("updated_at"))

    # ============================
    # RETURN HEADERS + LINES
    # ============================
    return_headers = SalesReturnHeader.query.filter_by(so_id=order_id).all()

    return_headers_data = []
    return_lines_data   = []

    for h in return_headers:
        header_dict = {
            "id": h.id,
            "status": h.status,
            "reason": h.reason,
            "notes": h.notes,
            "created_at": to_iso(h.created_at),
            "confirmed_at": to_iso(h.confirmed_at),
            "created_by_name": h.created_by.name if h.created_by else "-",
            "confirmed_by_name": h.confirmed_by.name if h.confirmed_by else "-",
        }

        lines_list = []
        for l in h.lines:
            line_dict = {
                "id": l.id,
                "header_id": h.id,
                "so_item_id": l.so_item_id,
                "item_id": l.item_id,
                "item_name": l.item.name if l.item else None,
                "returned_qty": float(l.returned_qty or 0),
                "unit_price": float(l.unit_price or 0),
            }

            lines_list.append(line_dict)
            return_lines_data.append(line_dict)

        header_dict["lines"] = lines_list
        return_headers_data.append(header_dict)

    # ============================
    # تحويل datetime داخل timeline
    # ============================
    for t in timeline:
        t["created_at"] = to_iso(t.get("created_at"))

    # ============================
    # Totals
    # ============================
    totals = {
        "ordered_sum": sum(float(it["quantity"]) for it in items),
        "shipped_sum": sum(float(it.get("shipped_qty", 0)) for it in items),
        "items_count": len(items),
        "total_amount": float(order.get("total_amount") or 0),
    }

    # ============================
    # الحالة — نستخدم الحالة الحقيقية من الـ DB فقط
    # ============================
    order["status"] = so.status
    order["status_sub"] = so.status_sub
    order["approval_status"] = so.approval_status

    # ============================================================
    #   WORKFLOW + APPROVAL CHAIN + PERMISSIONS
    # ============================================================
    workflow = {
        "status": so.status,
        "status_sub": so.status_sub,
        "approval_status": so.approval_status,

        "submitted_at": to_iso(so.submitted_at),
        "approved_at":  to_iso(so.approved_at),
        "rejected_at":  to_iso(so.rejected_at),
        "closed_at":    to_iso(so.closed_at),
        "reopened_at":  to_iso(so.reopened_at),

        "rejection_reason": so.rejection_reason,
        "close_reason":     so.close_reason,
    }

    # ============================
    # سلسلة الاعتماد
    # ============================
    chain = get_approval_chain(order_id)

    workflow["approval_chain"] = [
        {
            "id": s.id,
            "step_number": s.step_number,
            "role_required": s.role_required,
            "status": s.status,
            "skipped": s.skipped,

            "user_id": s.user_id,
            "user_name": s.user.name if getattr(s, "user", None) else "-",

            "approved_at": to_iso(s.approved_at),
            "comment": s.comment,
        }
        for s in chain
    ]

# ============================
    # ROLE DETECTION
    # ============================
    is_owner = current_user.is_owner

    is_sales_manager = any(
        "sales" in r.name.lower() and "manager" in r.name.lower()
        for r in (current_user.roles or [])
    )

    is_sales_officer = any(
        "sales" in r.name.lower() and "officer" in r.name.lower()
        for r in (current_user.roles or [])
    )

    is_finance = any(
        "accountant" in r.name.lower() or "finance" in r.name.lower()
        for r in (current_user.roles or [])
    )

    is_warehouse_manager = any(
        "warehouse" in r.name.lower() and "manager" in r.name.lower()
        for r in (current_user.roles or [])
    )

    is_warehouse_keeper = any(
        "warehouse" in r.name.lower() and "keeper" in r.name.lower()
        for r in (current_user.roles or [])
    )

    chain = workflow["approval_chain"]

    # ============================
    # WORKFLOW STATUS
    # ============================
    is_completed = bool(chain) and all(
        s["status"] in ["approved"] or s["skipped"]
        for s in chain
    )

    current_step = next((s for s in chain if s["status"] == "pending"), None)
    required_role = current_step["role_required"].lower() if current_step else None

    # ============================
    # APPROVAL LOGIC
    # ============================
    def user_matches_required_role():
        # OWNER approves only the CURRENT step
        if is_owner:
            return required_role in ["owner", "finance", "manager"]

        # SALES MANAGER approves only manager step
        if required_role == "manager" and is_sales_manager:
            return True

        # FINANCE approves only finance step
        if required_role == "finance" and is_finance:
            return True

        return False

    # ============================
    # PERMISSIONS
    # ============================
    workflow["permissions"] = {

        # SUBMIT
        "can_submit": (
            False if is_completed else
            (
                (current_user.can("sales_orders.submit") and so.status == "draft")
                or (is_sales_manager and so.status == "rejected")
                or is_owner
            )
        ),

        # APPROVAL
        "can_approve": (
            False if is_completed else user_matches_required_role()
        ),

        "can_reject": (
            False if is_completed else user_matches_required_role()
        ),

        # OVERRIDE — OWNER ONLY
        "can_override": (
            False if is_completed else is_owner
        ),

        # SHIPPING — Warehouse Manager + Sales Manager + Owner
        "can_ship": (
            is_warehouse_manager or is_sales_manager or is_owner
        ),

        # WAREHOUSE KEEPER TASKS
        "can_pick": (
            is_warehouse_keeper or is_warehouse_manager
        ),
        "can_pack": (
            is_warehouse_keeper or is_warehouse_manager
        ),
        "can_scan": (
            is_warehouse_keeper or is_warehouse_manager
        ),
        "can_putaway": (
            is_warehouse_keeper or is_warehouse_manager
        ),
        "can_count": (
            is_warehouse_keeper or is_warehouse_manager
        ),

        # OTHER ACTIONS
        "can_close": (
            current_user.can("sales_orders.close") or is_owner
        ),
        "can_return": (
            current_user.can("sales_orders.return") or is_owner
        ),
        "can_reopen": (
            current_user.can("sales_orders.reopen") or is_owner
        ),
    }

    # EDITING RIGHTS — Owner + Sales Manager + Sales Officer
    workflow["permissions"]["can_edit"]        = is_owner or is_sales_manager or is_sales_officer
    workflow["permissions"]["can_edit_items"]  = is_owner or is_sales_manager or is_sales_officer
    workflow["permissions"]["can_edit_prices"] = is_owner or is_sales_manager or is_sales_officer
    
# ============================
    # FINAL RETURN
    # ============================
    return {
        "order": order,
        "items": items,
        "files": files,
        "timeline": timeline,
        "delivery": delivery,
        "delivery_lines": delivery_lines,

        "return_headers": return_headers_data,
        "return_lines": return_lines_data,

        # 🔥 NEW — الحقول التشغيلية الخاصة بأمر البيع
        "operations_profile": so.operational_data or {},

        "extra": extra,
        "stats": stats,
        "totals": totals,

        "workflow": workflow,
    }