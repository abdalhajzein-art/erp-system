from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from models.sales_orders import SalesOrder

from blueprints.sales_orders.services import (
    list_sales_orders,
    get_sales_order,
    create_sales_order,
    update_sales_order,
    delete_sales_order,
    add_item_to_order,
    update_order_item,
    delete_order_item,
    confirm_order,
    deliver_order,
    cancel_order,
    report_sales,
)

bp = Blueprint("sales_orders_api", __name__, url_prefix="/api/sales-orders")


# ============================================================
#   1) قائمة أوامر البيع
# ============================================================
@bp.get("")
@require_auth
@permission_required("SALES_ORDERS_VIEW")
def api_list_sales_orders():
    return {"ok": True, "orders": list_sales_orders()}


# ============================================================
#   2) تفاصيل أمر بيع
# ============================================================
@bp.get("/<int:id>")
@require_auth
@permission_required("SALES_ORDERS_VIEW")
def api_get_sales_order(id):
    order = get_sales_order(id)
    if not order:
        return {"ok": False, "error": "not_found"}, 404

    return {"ok": True, "order": order}


# ============================================================
#   3) إنشاء أمر بيع
# ============================================================
@bp.post("")
@require_auth
@permission_required("SALES_ORDERS_ADD")
def api_create_sales_order():
    data = request.get_json() or {}
    if not data:
        return {"ok": False, "error": "invalid_payload"}, 400

    new_id = create_sales_order(data)
    return {"ok": True, "id": new_id}


# ============================================================
#   4) تحديث أمر بيع
# ============================================================
@bp.put("/<int:id>")
@require_auth
@permission_required("SALES_ORDERS_EDIT")
def api_update_sales_order(id):
    data = request.get_json() or {}
    update_sales_order(id, data)
    return {"ok": True}


# ============================================================
#   5) حذف أمر بيع
# ============================================================
@bp.delete("/<int:id>")
@require_auth
@permission_required("SALES_ORDERS_DELETE")
def api_delete_sales_order(id):
    delete_sales_order(id)
    return {"ok": True}


# ============================================================
#   6) عناصر أمر البيع
# ============================================================

@bp.post("/<int:order_id>/items")
@require_auth
@permission_required("SALES_ORDERS_EDIT")
def api_add_item(order_id):
    data = request.get_json() or {}
    add_item_to_order(order_id, data)
    return {"ok": True}


@bp.put("/<int:order_id>/items/<int:item_id>")
@require_auth
@permission_required("SALES_ORDERS_EDIT")
def api_update_item(order_id, item_id):
    data = request.get_json() or {}
    update_order_item(item_id, data)
    return {"ok": True}


@bp.delete("/<int:order_id>/items/<int:item_id>")
@require_auth
@permission_required("SALES_ORDERS_EDIT")
def api_delete_item(order_id, item_id):
    delete_order_item(item_id)
    return {"ok": True}


# ============================================================
#   7) إدارة الحالات
# ============================================================

@bp.post("/confirm/<int:id>")
@require_auth
@permission_required("SALES_ORDERS_EDIT")
def api_confirm(id):
    if confirm_order(id):
        return {"ok": True}
    return {"ok": False, "error": "cannot_confirm"}, 400


@bp.post("/deliver/<int:id>")
@require_auth
@permission_required("SALES_ORDERS_EDIT")
def api_deliver(id):
    if deliver_order(id):
        return {"ok": True}
    return {"ok": False, "error": "cannot_deliver"}, 400


@bp.post("/cancel/<int:id>")
@require_auth
@permission_required("SALES_ORDERS_EDIT")
def api_cancel(id):
    if cancel_order(id):
        return {"ok": True}
    return {"ok": False, "error": "cannot_cancel"}, 400


# ============================================================
#   8) تقرير المبيعات (JSON)
# ============================================================
@bp.get("/report")
@require_auth
@permission_required("SALES_ORDERS_VIEW")
def api_sales_report():
    filters = {
        "customer_id": request.args.get("customer_id"),
        "warehouse_id": request.args.get("warehouse_id"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
    }

    report, total = report_sales(filters)

    return {
        "ok": True,
        "report": report,
        "total": total
    }