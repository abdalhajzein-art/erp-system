from extensions import db
from flask import Blueprint, request
from flask_login import login_required
from rbac.middleware.access_control import permission_required
from flask_login import current_user

# الموديل الأساسي
from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

# خدمات CRUD الأساسية
from modules.purchase_orders.services.purchase_orders_service import (
    list_purchase_orders_for_api,
    create_purchase_order,
    update_purchase_order,
    delete_purchase_order,
    search_purchase_orders,
    list_purchase_orders,
)

# FullView
from modules.purchase_orders.services.fullview_service import (
    get_purchase_order_full,
)

# خدمات الأصناف داخل أمر الشراء
from modules.purchase_orders.services.core_service import (
    add_item_to_purchase_order,
    update_purchase_order_item,
    delete_purchase_order_item,
)

# دوال الـ Workflow الأساسية
from modules.purchase_orders.workflow import (
    approve_po,
    cancel_po,
    receive_po,
    POStatus,
)

# دوال الـ Workflow الإضافية
from modules.purchase_orders.services.workflow_service import (
    submit_purchase_order,
    close_purchase_order,
    reopen_purchase_order,
)

# سلسلة الاعتماد
from modules.purchase_orders.services.approval_chain_service import (
    get_approval_chain,
    approve_step,
    reject_step,
    override_approval_chain,
)

# التقارير
from modules.purchase_orders.services.report_service import (
    report_purchases,
)

# ============================================================
#   BLUEPRINT (prefix = /api/purchase-orders)
# ============================================================
bp = Blueprint("purchase_orders_api", __name__, url_prefix="/api/purchase-orders")


# ============================================================
#   0) SMART SEARCH
# ============================================================
@bp.get("/search")
@login_required
@permission_required("purchase_orders.view")
def api_purchase_orders_search():

    filters = {
        "q": request.args.get("q", "").strip(),
        "supplier": request.args.get("supplier") or None,
        "warehouse": request.args.get("warehouse") or None,
        "status": request.args.get("status") or None,
        "date_from": request.args.get("date_from") or None,
        "date_to": request.args.get("date_to") or None,
        "total_min": request.args.get("total_min") or None,
        "total_max": request.args.get("total_max") or None,
        "has_files": request.args.get("has_files") or None,
    }

    from modules.purchase_orders.services.search_service import list_purchase_orders
    try:
        results = list_purchase_orders(filters)
    except (TypeError, ValueError):
        return {"ok": False, "msg": "invalid_filters"}, 400

    return {"ok": True, "items": results}


# ============================================================
#   1) LIST
# ============================================================
@bp.get("")
@login_required
@permission_required("purchase_orders.view")
def api_list_purchase_orders():
    q = request.args.get("q")
    status = request.args.get("status")
    supplier_id = request.args.get("supplier_id")
    warehouse_id = request.args.get("warehouse_id")

    if q or status or supplier_id or warehouse_id:
        results = search_purchase_orders(
            q=q,
            status=status,
            supplier_id=supplier_id,
            warehouse_id=warehouse_id
        )

        return {
            "ok": True,
            "orders": results.get("purchase_orders", []),
            "suppliers": results.get("suppliers", []),
            "items": results.get("items", []),
            "warehouses": results.get("warehouses", []),
            "intent": results.get("intent"),
            "stats": results.get("stats"),
        }

    return {
        "ok": True,
        "purchase_orders": list_purchase_orders_for_api()
    }


# ============================================================
#   2) FULLVIEW — PURCHASE ORDER
# ============================================================
@bp.get("/<int:id>/full")
@login_required
@permission_required("purchase_orders.view")
def api_get_purchase_order_full(id):
    data = get_purchase_order_full(id)

    return {
        "ok": True,
        "order": data["order"],
        "items": data["items"],
        "files": data["files"],
        "timeline": data["timeline"],
        "receiving": data["receiving"],
        "receiving_lines": data.get("receiving_lines", []),

        "return_lines": data.get("return_lines", []),
        "return_headers": data.get("return_headers", []),

        # 🔥 أضف الشحنات هنا
        "shipments": data.get("shipments", []),

        "details": {
            "order": data["order"],
            "items": data["items"],
            "receiving_lines": data.get("receiving_lines", []),
            "return_lines": data.get("return_lines", []),
            "return_headers": data.get("return_headers", []),

            # 🔥 وأضفها هنا أيضًا
            "shipments": data.get("shipments", []),
        },
    }


# ============================================================
#   3) CREATE
# ============================================================
@bp.post("")
@login_required
@permission_required("purchase_orders.add")
def api_create_purchase_order():
    data = request.get_json() or {}
    data["created_by_id"] = current_user.id
    new_id = create_purchase_order(data)
    return {"ok": True, "id": new_id}


# ============================================================
#   4) UPDATE
# ============================================================
@bp.put("/<int:id>")
@login_required
@permission_required("purchase_orders.edit")
def api_update_purchase_order(id):
    data = request.get_json() or {}
    update_purchase_order(id, data)
    return {"ok": True}


# ============================================================
#   5) DELETE
# ============================================================
@bp.delete("/<int:id>")
@login_required
@permission_required("purchase_orders.delete")
def api_delete_purchase_order(id):
    delete_purchase_order(id)
    return {"ok": True}


# ============================================================
#   6) ITEMS
# ============================================================
@bp.post("/<int:order_id>/items")
@login_required
@permission_required("purchase_orders.edit")
def api_add_item(order_id):
    data = request.get_json() or {}
    add_item_to_purchase_order(order_id, data)
    return {"ok": True}


@bp.put("/<int:order_id>/items/<int:item_id>")
@login_required
@permission_required("purchase_orders.edit")
def api_update_item(order_id, item_id):
    data = request.get_json() or {}
    update_purchase_order_item(item_id, data)
    return {"ok": True}


@bp.delete("/<int:order_id>/items/<int:item_id>")
@login_required
@permission_required("purchase_orders.edit")
def api_delete_item(order_id, item_id):
    delete_purchase_order_item(item_id)
    return {"ok": True}


# ============================================================
#   7) WORKFLOW — EXISTING
# ============================================================
@bp.post("/<int:id>/approve")
@login_required
@permission_required("purchase_orders.edit")
def api_approve(id):
    from flask_login import current_user
    po = PurchaseOrder.query.get_or_404(id)

    try:
        approve_po(po, current_user)
        db.session.commit()
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@bp.post("/<int:id>/cancel")
@login_required
@permission_required("purchase_orders.edit")
def api_cancel(id):
    from flask_login import current_user
    po = PurchaseOrder.query.get_or_404(id)

    try:
        cancel_po(po, current_user)
        db.session.commit()
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ============================================================
#   7.1) RECEIVE
# ============================================================
@bp.post("/<int:id>/receive")
@login_required
@permission_required("purchase_orders.edit")
def api_receive(id):
    data = request.get_json() or {}
    lines = data.get("lines") or []

    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
    order = PurchaseOrder.query.get_or_404(id)

    if not lines:
        return {"ok": False, "error": "لا يوجد كميات للاستلام"}, 400

    from modules.receiving.services.receiving_service import ReceivingService

    header = ReceivingService.create_receiving(
        supplier_id=order.supplier_id,
        warehouse_id=order.warehouse_id,
        po_id=order.id,
        notes=f"استلام مرتبط بأمر شراء رقم {order.po_number}",
    )

    ReceivingService.add_lines(header.id, lines)
    ReceivingService.confirm_receiving(header.id)

    total_ordered = sum((it.quantity or 0) for it in order.items)
    total_received = sum(
        (rl.received_qty or 0)
        for h in order.receiving_headers
        for rl in h.lines
    )

    if total_received == 0:
        new_status = "approved"
    elif total_received < total_ordered:
        new_status = "partial"
    else:
        new_status = "received"

    order.status = new_status

    from app import db
    db.session.commit()

    return {"ok": True, "status": new_status}


# ============================================================
#   7.2) RETURNS
# ============================================================
from modules.purchase_orders.services.purchase_return_service import PurchaseReturnService
from modules.purchase_orders.models.purchase_return_model import PurchaseReturnHeader


@bp.get("/<int:id>/returns")
@login_required
@permission_required("purchase_orders.view")
def api_list_returns(id):
    headers = PurchaseReturnHeader.query.filter_by(po_id=id).all()

    return {
        "ok": True,
        "returns": [
            {
                "id": h.id,
                "status": h.status,
                "reason": h.reason,
                "notes": h.notes,
                "created_at": h.created_at,
                "confirmed_at": h.confirmed_at,
                "created_by_name": h.created_by.name if h.created_by else "-",
                "confirmed_by_name": h.confirmed_by.name if h.confirmed_by else "-",
                "lines": [
                    {
                        "id": l.id,
                        "item_id": l.item_id,
                        "po_item_id": l.po_item_id,
                        "returned_qty": l.returned_qty,
                        "unit_price": l.unit_price,
                        "item_name": l.item.name if l.item else "-",
                        "item_code": l.item.code if l.item else "-",
                    }
                    for l in h.lines
                ]
            }
            for h in headers
        ]
    }


@bp.post("/<int:id>/return/create")
@login_required
@permission_required("purchase_orders.edit")
def api_create_return(id):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
    order = PurchaseOrder.query.get_or_404(id)

    data = request.get_json() or {}

    header = PurchaseReturnService.create_return(
        po_id=order.id,
        supplier_id=order.supplier_id,
        warehouse_id=order.warehouse_id,
        reason=data.get("reason"),
        notes=data.get("notes"),
    )

    return {"ok": True, "return_id": header.id}


@bp.post("/<int:id>/return/<int:return_id>/lines")
@login_required
@permission_required("purchase_orders.edit")
def api_add_return_lines(id, return_id):
    data = request.get_json() or {}
    lines = data.get("lines") or []

    PurchaseReturnService.add_lines(return_id, lines)

    return {"ok": True}


@bp.post("/<int:id>/return/<int:return_id>/confirm")
@login_required
@permission_required("purchase_orders.edit")
def api_confirm_return(id, return_id):
    data = request.get_json() or {}
    lines = data.get("lines") or None

    header = PurchaseReturnService.confirm_return(return_id, lines)

    return {"ok": True, "status": header.status}


# ============================================================
#   7.3) WORKFLOW — NEW ENDPOINTS
# ============================================================

@bp.post("/<int:id>/submit")
@login_required
@permission_required("purchase_orders.submit")
def api_submit(id):
    from flask_login import current_user
    return submit_purchase_order(id, None, current_user.id)


# ❌ إلغاء approve القديم
@bp.post("/<int:id>/approve")
@login_required
def api_approve_blocked(id):
    return {"ok": False, "error": "تم إلغاء هذا المسار. استخدم /approve-step بدلاً منه."}, 400


# ❌ إلغاء reject القديم
@bp.post("/<int:id>/reject")
@login_required
def api_reject_blocked(id):
    return {"ok": False, "error": "تم إلغاء هذا المسار. استخدم /reject-step بدلاً منه."}, 400


@bp.post("/<int:id>/close")
@login_required
@permission_required("purchase_orders.edit")
def api_close(id):
    data = request.get_json() or {}
    reason = data.get("reason")
    from flask_login import current_user
    return close_purchase_order(id, reason, current_user.id)


@bp.post("/<int:id>/reopen")
@login_required
@permission_required("purchase_orders.edit")
def api_reopen(id):
    from flask_login import current_user
    return reopen_purchase_order(id, current_user.id)

# ============================================================
#   7.4) APPROVAL CHAIN — NEW ENDPOINTS
# ============================================================

@bp.get("/<int:id>/approval-chain")
@login_required
@permission_required("purchase_orders.view")
def api_get_approval_chain(id):
    chain = get_approval_chain(id)

    return {
        "ok": True,
        "chain": [
            {
                "id": s.id,
                "step_number": s.step_number,
                "role_required": s.role_required,
                "status": s.status,
                "skipped": s.skipped,
                "approved_at": s.approved_at,
                "user_id": s.user_id,
            }
            for s in chain
        ]
    }


@bp.post("/<int:id>/approve-step")
@login_required
@permission_required("purchase_orders.approve")
def api_approve_step(id):
    from flask_login import current_user
    return approve_step(id, current_user)


@bp.post("/<int:id>/reject-step")
@login_required
@permission_required("purchase_orders.approve")
def api_reject_step(id):
    data = request.get_json() or {}
    reason = data.get("reason")
    from flask_login import current_user
    return reject_step(id, reason, current_user)


@bp.post("/<int:id>/override-approval")
@login_required
@permission_required("purchase_orders.override_approval")
def api_override_approval(id):
    from flask_login import current_user
    return override_approval_chain(id, current_user)
    
# ============================================================
#   UPDATE-FULL
# ============================================================
@bp.post("/<int:id>/update-full")
@login_required
@permission_required("purchase_orders.edit")
def api_update_full_purchase_order(id):
    data = request.get_json() or {}

    ok = update_purchase_order(id, data)
    if not ok:
        return {"ok": False, "error": "لا يمكن تعديل هذا الطلب"}, 400

    return {"ok": True}


# ============================================================
#   8) REPORT
# ============================================================
@bp.get("/report")
@login_required
@permission_required("purchase_orders.view")
def api_purchases_report():
    filters = {
        "supplier_id": request.args.get("supplier_id"),
        "warehouse_id": request.args.get("warehouse_id"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
    }

    # المرحلة 6: الخدمة ترجع (report, total) — كان الزوج يُرسل كقائمة واحدة فيكسر شكل الاستجابة
    report, total = report_purchases(filters)

    return {"ok": True, "report": report, "total": total}