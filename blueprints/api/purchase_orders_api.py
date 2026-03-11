from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from models.purchase_orders import PurchaseOrder

from blueprints.purchase_orders.services import (
    list_purchase_orders,
    get_purchase_order_details,
    get_purchase_order_extra,
    get_purchase_order_stats,
    get_order_files,
    get_order_timeline,
    create_purchase_order,
    update_purchase_order,
    delete_purchase_order,
    add_item_to_order,
    update_order_item,
    delete_order_item,
    approve_order,
    receive_order,
    cancel_order,
    get_warehouse_purchase_data,
)

bp = Blueprint("purchase_orders_api", __name__, url_prefix="/api/purchase-orders")


# ============================================================
#   1) قائمة أوامر الشراء
# ============================================================
@bp.get("")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_list():
    filters = {
        "q": request.args.get("q", "").strip(),
        "supplier": request.args.get("supplier"),
        "warehouse": request.args.get("warehouse"),
        "status": request.args.get("status"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
        "total_min": request.args.get("total_min"),
        "total_max": request.args.get("total_max"),
        "has_files": request.args.get("has_files"),
    }
    return {"ok": True, "items": list_purchase_orders(filters)}


# ============================================================
#   2) FullView — تفاصيل أمر الشراء
# ============================================================
@bp.get("/details/<int:order_id>")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_details(order_id):
    details = get_purchase_order_details(order_id)
    return {
        "ok": True,
        "order": details.get("order"),
        "items": details.get("items"),
        "files": details.get("files"),
        "timeline": details.get("timeline"),
        "extra": get_purchase_order_extra(order_id),
        "stats": get_purchase_order_stats(order_id),
    }


@bp.get("/stats/<int:order_id>")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_stats(order_id):
    return {"ok": True, "stats": get_purchase_order_stats(order_id)}


@bp.get("/extra/<int:order_id>")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_extra(order_id):
    return {"ok": True, "extra": get_purchase_order_extra(order_id)}


@bp.get("/files/<int:order_id>")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_files(order_id):
    return {"ok": True, "files": get_order_files(order_id)}


@bp.get("/timeline/<int:order_id>")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_timeline(order_id):
    return {"ok": True, "timeline": get_order_timeline(order_id)}


# ============================================================
#   3) إنشاء أمر شراء
# ============================================================
@bp.post("")
@require_auth
@permission_required("PURCHASE_ORDERS_ADD")
def api_create_po():
    data = request.get_json() or {}
    if not data:
        return {"ok": False, "error": "invalid_payload"}, 400
    return {"ok": True, "id": create_purchase_order(data)}


# ============================================================
#   4) تحديث كامل للطلب (Edit Modal)
# ============================================================
@bp.post("/update-full/<int:id>")
@require_auth
@permission_required("PURCHASE_ORDERS_EDIT")
def api_update_full(id):
    data = request.get_json() or {}

    order_data = data.get("order")
    items_data = data.get("items", [])

    if not order_data:
        return {"ok": False, "error": "missing_order_data"}, 400

    update_purchase_order(id, {
        "supplier_id": order_data.get("supplier_id"),
        "warehouse_id": order_data.get("warehouse_id"),
        "date": order_data.get("order_date"),
        "expected_date": order_data.get("expected_date"),
        "po_type": order_data.get("po_type"),
        "currency": order_data.get("currency"),
        "exchange_rate": order_data.get("exchange_rate"),
        "status": order_data.get("status"),
        "discount": order_data.get("discount"),
        "tax_rate": order_data.get("tax_rate"),
        "notes": order_data.get("notes"),
        "internal_notes": order_data.get("internal_notes"),
    })

    existing_items = {str(i.id): i for i in PurchaseOrder.query.get(id).items}
    received_ids = set()

    for item in items_data:
        row_id = item.get("item_id")

        if row_id and str(row_id) in existing_items:
            received_ids.add(str(row_id))
            update_order_item(row_id, {
                "quantity": item.get("quantity"),
                "unit_price": item.get("unit_price"),
                "discount": item.get("discount"),
                "unit": item.get("unit"),
                "tax_rate": item.get("tax_rate"),
                "description": item.get("description"),
            })
        else:
            add_item_to_order(id, {
                "item_id": None,
                "quantity": item.get("quantity"),
                "unit_price": item.get("unit_price"),
                "discount": item.get("discount"),
                "unit": item.get("unit"),
                "tax_rate": item.get("tax_rate"),
                "description": item.get("description"),
            })

    for old_id, old_item in existing_items.items():
        if old_id not in received_ids:
            delete_order_item(old_item.id)

    return {"ok": True, "message": "updated"}


# ============================================================
#   5) حذف أمر شراء
# ============================================================
@bp.delete("/<int:id>")
@require_auth
@permission_required("PURCHASE_ORDERS_DELETE")
def api_delete_po(id):
    delete_purchase_order(id)
    return {"ok": True}


# ============================================================
#   6) تغيير الحالة
# ============================================================
@bp.post("/approve/<int:id>")
@require_auth
@permission_required("PURCHASE_ORDERS_EDIT")
def api_approve(id):
    approve_order(id)
    return {"ok": True}


@bp.post("/receive/<int:id>")
@require_auth
@permission_required("PURCHASE_ORDERS_EDIT")
def api_receive(id):
    receive_order(id)
    return {"ok": True}


@bp.post("/cancel/<int:id>")
@require_auth
@permission_required("PURCHASE_ORDERS_EDIT")
def api_cancel(id):
    cancel_order(id)
    return {"ok": True}


# ============================================================
#   7) Warehouse APIs
# ============================================================
@bp.get("/warehouse/<int:warehouse_id>")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_warehouse_details(warehouse_id):
    warehouse, pos = get_warehouse_purchase_data(warehouse_id)
    if not warehouse:
        return {"ok": False, "error": "Warehouse not found"}, 404

    return {
        "ok": True,
        "warehouse": {
            "id": warehouse.id,
            "name": warehouse.name,
            "location": warehouse.location,
        },
        "stats": {
            "po_count": len(pos),
            "last_po_number": pos[0].po_number if pos else None,
            "last_po_date": str(pos[0].created_at.date()) if pos else None,
            "total_purchases": sum([p.total_amount or 0 for p in pos]),
        },
        "purchase_orders": [
            {
                "id": p.id,
                "po_number": p.po_number,
                "supplier": p.supplier.name if p.supplier else None,
                "total": p.total_amount,
                "date": str(p.created_at.date()),
                "status": p.status,
            }
            for p in pos
        ]
    }


@bp.get("/warehouse/<int:warehouse_id>/suppliers")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_warehouse_suppliers(warehouse_id):
    pos = PurchaseOrder.query.filter_by(warehouse_id=warehouse_id).order_by(PurchaseOrder.order_date.desc()).all()
    suppliers_map = {}

    for po in pos:
        s = po.supplier
        if not s:
            continue

        if s.id not in suppliers_map:
            suppliers_map[s.id] = {
                "name": s.name,
                "po_count": 0,
                "total_amount": 0,
                "last_date": None,
                "max_order": 0,
            }
        entry = suppliers_map[s.id]
        entry["po_count"] += 1
        entry["total_amount"] += po.grand_total or 0

        if not entry["last_date"] or po.order_date > entry["last_date"]:
            entry["last_date"] = po.order_date
            entry["max_order"] = po.grand_total or entry["max_order"]

    return {
        "ok": True,
        "suppliers": [
            {
                "name": v["name"],
                "po_count": v["po_count"],
                "total_amount": v["total_amount"],
                "last_date": str(v["last_date"].date()) if v["last_date"] else None,
                "max_order": v["max_order"],
            }
            for v in suppliers_map.values()
        ]
    }


@bp.get("/warehouse/<int:warehouse_id>/items")
@require_auth
@permission_required("PURCHASE_ORDERS_VIEW")
def api_warehouse_items(warehouse_id):
    pos = PurchaseOrder.query.filter_by(warehouse_id=warehouse_id).order_by(PurchaseOrder.order_date.desc()).all()
    items_map = {}

    for po in pos:
        for it in po.items:
            item = it.item
            if not item:
                continue

            if item.id not in items_map:
                items_map[item.id] = {
                    "name": item.name,
                    "total_qty": 0,
                    "last_price": None,
                    "last_supplier": None,
                    "last_date": None,
                    "po_count": 0,
                }

            entry = items_map[item.id]
            entry["total_qty"] += it.quantity
            entry["po_count"] += 1

            if not entry["last_date"] or po.order_date > entry["last_date"]:
                entry["last_date"] = po.order_date
                entry["last_price"] = it.unit_price
                entry["last_supplier"] = po.supplier.name if po.supplier else None

    return {
        "ok": True,
        "items": [
            {
                "name": v["name"],
                "total_qty": v["total_qty"],
                "last_price": v["last_price"],
                "last_supplier": v["last_supplier"],
                "last_date": str(v["last_date"].date()) if v["last_date"] else None,
                "po_count": v["po_count"],
            }
            for v in items_map.values()
        ]
    }