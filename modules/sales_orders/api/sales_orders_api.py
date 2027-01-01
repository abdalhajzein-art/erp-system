from flask import Blueprint, request
from flask_login import login_required
from rbac.middleware.access_control import permission_required

# CRUD + Listing
from modules.sales_orders.services.sales_orders_service import (
    list_sales_orders_for_api,
    create_sales_order,
    update_sales_order,
    delete_sales_order,
    add_item_to_order,
    update_order_item,
    delete_order_item,
    search_sales_orders,
    list_sales_orders,
)

# 🔥 FullView الصحيح — مثل المشتريات
from modules.sales_orders.services.fullview_service import (
    get_sales_order_full,
)

# Workflow
from modules.sales_orders.services.workflow_service import (
    approve_sales_order,
    cancel_sales_order,
    ship_sales_order,
)

# Reports
from modules.sales_orders.services.report_service import (
    report_sales,
)

# ============================================================
#   BLUEPRINT (prefix = /api/sales-orders)
# ============================================================
bp = Blueprint("sales_orders_api", __name__, url_prefix="/api/sales-orders")


# ============================================================
#   0) SMART SEARCH
# ============================================================
@bp.get("/search")
@login_required
@permission_required("sales_orders.view")
def api_sales_orders_search():

    filters = {
        "q": request.args.get("q", "").strip(),
        "customer": request.args.get("customer") or None,
        "warehouse": request.args.get("warehouse") or None,
        "status": request.args.get("status") or None,
        "date_from": request.args.get("date_from") or None,
        "date_to": request.args.get("date_to") or None,
        "total_min": request.args.get("total_min") or None,
        "total_max": request.args.get("total_max") or None,
        "has_files": request.args.get("has_files") or None,
    }

    from modules.sales_orders.services.search_service import list_sales_orders
    try:
        results = list_sales_orders(filters)
    except (TypeError, ValueError):
        return {"ok": False, "msg": "invalid_filters"}, 400

    return {"ok": True, "items": results}


# ============================================================
#   1) LIST
# ============================================================
@bp.get("")
@login_required
@permission_required("sales_orders.view")
def api_list_sales_orders():
    q = request.args.get("q")
    status = request.args.get("status")
    customer_id = request.args.get("customer_id")
    warehouse_id = request.args.get("warehouse_id")

    if q or status or customer_id or warehouse_id:
        results = search_sales_orders(
            q=q,
            status=status,
            customer_id=customer_id,
            warehouse_id=warehouse_id
        )
        return {"ok": True, "orders": results}

    return {"ok": True, "orders": list_sales_orders_for_api()}


# ============================================================
#   2) FULLVIEW — SALES ORDER (FULLVIEW STYLE مثل المشتريات)
# ============================================================
@bp.get("/<int:id>/full")
@login_required
@permission_required("sales_orders.view")
def api_get_sales_order_full(id):
    data = get_sales_order_full(id)
    return {
        "ok": True,
        **data
    }
# ============================================================
#   3) CREATE
# ============================================================
@bp.post("")
@login_required
@permission_required("sales_orders.add")
def api_create_sales_order():
    data = request.get_json() or {}
    new_id = create_sales_order(data)
    return {"ok": True, "id": new_id}


# ============================================================
#   4) UPDATE
# ============================================================
@bp.put("/<int:id>")
@login_required
@permission_required("sales_orders.edit")
def api_update_sales_order(id):
    data = request.get_json() or {}
    update_sales_order(id, data)
    return {"ok": True}


# ============================================================
#   5) DELETE
# ============================================================
@bp.delete("/<int:id>")
@login_required
@permission_required("sales_orders.delete")
def api_delete_sales_order(id):
    delete_sales_order(id)
    return {"ok": True}


# ============================================================
#   6) ITEMS
# ============================================================
@bp.post("/<int:order_id>/items")
@login_required
@permission_required("sales_orders.edit")
def api_add_item(order_id):
    data = request.get_json() or {}
    add_item_to_order(order_id, data)
    return {"ok": True}


@bp.put("/<int:order_id>/items/<int:item_id>")
@login_required
@permission_required("sales_orders.edit")
def api_update_item(order_id, item_id):
    data = request.get_json() or {}
    update_order_item(item_id, data)
    return {"ok": True}


@bp.delete("/<int:order_id>/items/<int:item_id>")
@login_required
@permission_required("sales_orders.edit")
def api_delete_item(order_id, item_id):
    delete_order_item(item_id)
    return {"ok": True}


# ============================================================
#   7) WORKFLOW
# ============================================================
@bp.post("/<int:id>/approve")
@login_required
@permission_required("sales_orders.edit")
def api_approve(id):
    result = approve_sales_order(id)
    if not result.get("ok"):
        return result, 400
    return result


@bp.post("/<int:id>/cancel")
@login_required
@permission_required("sales_orders.edit")
def api_cancel(id):
    cancel_sales_order(id)
    return {"ok": True}


@bp.post("/<int:id>/ship")
@login_required
@permission_required("sales_orders.ship")
def api_ship(id):
    data = request.get_json() or {}
    lines = data.get("lines") or []

    from modules.sales_orders.services.workflow_service import ship_sales_order

    result = ship_sales_order(id, lines)
    if not result.get("ok"):
        return result, 400

    return result

# ============================================================
#   7-B) APPROVAL CHAIN (ADMIN WORKFLOW)
# ============================================================

from modules.sales_orders.services.approval_chain_service import (
    get_approval_chain,
    approve_step,
    reject_step,
    override_approval_chain,
)

# ------------------------------------------------------------
#   GET APPROVAL CHAIN
# ------------------------------------------------------------
@bp.get("/<int:id>/approval-chain")
@login_required
@permission_required("sales_orders.view")
def api_get_approval_chain(id):
    chain = get_approval_chain(id)
    data = [
        {
            "id": s.id,
            "step_number": s.step_number,
            "role_required": s.role_required,
            "status": s.status,
            "skipped": s.skipped,
            "user_id": s.user_id,
            "approved_at": s.approved_at,
            "comment": s.comment,
        }
        for s in chain
    ]
    return {"ok": True, "chain": data}

# ------------------------------------------------------------
#   APPROVE CURRENT STEP
# ------------------------------------------------------------
@bp.post("/<int:id>/approve-step")
@login_required
@permission_required("sales_orders.approve")
def api_approve_step(id):
    from flask_login import current_user
    result = approve_step(id, current_user)
    if not result.get("ok"):
        return result, 400
    return {"ok": True}

# ------------------------------------------------------------
#   REJECT CURRENT STEP
# ------------------------------------------------------------
@bp.post("/<int:id>/reject-step")
@login_required
@permission_required("sales_orders.approve")
def api_reject_step(id):
    from flask_login import current_user
    payload = request.get_json() or {}
    reason = payload.get("reason") or ""
    result = reject_step(id, reason, current_user)
    if not result.get("ok"):
        return result, 400
    return {"ok": True}

# ------------------------------------------------------------
#   OVERRIDE ENTIRE CHAIN
# ------------------------------------------------------------
@bp.post("/<int:id>/override-approval")
@login_required
@permission_required("sales_orders.override_approval")
def api_override_chain(id):
    from flask_login import current_user
    result = override_approval_chain(id, current_user)
    if not result.get("ok"):
        return result, 400
    return {"ok": True}
    
# ------------------------------------------------------------
#   SUBMIT SALES ORDER — إرسال أمر البيع للاعتماد
# ------------------------------------------------------------
@bp.post("/<int:id>/submit")
@login_required
@permission_required("sales_orders.submit")
def api_submit_sales_order(id):
    from modules.sales_orders.services.workflow_service import submit_sales_order

    result = submit_sales_order(id)
    if not result.get("ok"):
        return result, 400

    return {"ok": True}
        
# ============================================================
#   UPDATE-FULL (للمراجعة في FullView)
# ============================================================
@bp.post("/<int:id>/update-full")
@login_required
@permission_required("sales_orders.edit")
def api_update_full_sales_order(id):
    data = request.get_json() or {}

    ok = update_sales_order(id, data)
    if not ok:
        return {"ok": False, "error": "لا يمكن تعديل هذا الطلب"}, 400

    return {"ok": True}
    
# ============================================================
#   8) REPORT
# ============================================================
@bp.get("/report")
@login_required
@permission_required("sales_orders.view")
def api_sales_report():
    filters = {
        "customer_id": request.args.get("customer_id"),
        "warehouse_id": request.args.get("warehouse_id"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
    }

    report, total = report_sales(filters)
    return {"ok": True, "report": report, "total": total}


# ============================================================
#   9) FULLVIEW API — مستقل عن sales-orders
# ============================================================

from modules.sales_orders.services.fullview_service import (
    get_customer_fullview_sales,
    get_item_fullview_sales,
    get_warehouse_fullview_sales,
)

full_bp = Blueprint("fullview_api", __name__, url_prefix="/api")

# ITEM
@full_bp.get("/items/<int:id>/full")
@login_required
def api_item_full(id):
    data = get_item_fullview_sales(id)
    return {"ok": True, "data": data}

# CUSTOMER
@full_bp.get("/customers/<int:id>/full")
@login_required
def api_customer_full(id):
    data = get_customer_fullview_sales(id)
    return {"ok": True, "data": data}

# WAREHOUSE
@full_bp.get("/warehouses/<int:id>/full")
@login_required
def api_warehouse_full(id):
    data = get_warehouse_fullview_sales(id)
    return {"ok": True, "data": data}

    
# ============================================================
#   SALES RETURN API
# ============================================================

from modules.sales_orders.services.sales_return_service import (
    SalesReturnService
)

from modules.sales_orders.models.sales_return_model import (
    SalesReturnHeader,
    SalesReturnLine
)


# ------------------------------------------------------------
#   1) LIST RETURNS FOR SALES ORDER
# ------------------------------------------------------------
@bp.get("/<int:so_id>/returns")
@login_required
@permission_required("sales_orders.view")
def api_list_sales_returns(so_id):

    headers = (
        SalesReturnHeader.query
        .filter_by(so_id=so_id)
        .order_by(SalesReturnHeader.id.desc())
        .all()
    )

    data = []
    for h in headers:
        data.append({
            "id": h.id,
            "status": h.status,
            "reason": h.reason,
            "notes": h.notes,
            "created_at": h.created_at,
            "confirmed_at": h.confirmed_at,
            "lines": [
                {
                    "id": l.id,
                    "item_id": l.item_id,
                    "item_name": l.item.name if l.item else None,
                    "returned_qty": l.returned_qty,
                    "unit_price": l.unit_price,
                }
                for l in h.lines
            ]
        })

    return {"ok": True, "returns": data}


# ------------------------------------------------------------
#   2) CREATE RETURN HEADER
# ------------------------------------------------------------
@bp.post("/<int:so_id>/return/create")
@login_required
@permission_required("sales_orders.edit")
def api_create_sales_return(so_id):

    payload = request.get_json() or {}

    reason       = payload.get("reason")
    notes        = payload.get("notes")
    customer_id  = payload.get("customer_id")
    warehouse_id = payload.get("warehouse_id")

    if not customer_id or not warehouse_id:
        return {"ok": False, "error": "customer_id و warehouse_id مطلوبان"}, 400

    header = SalesReturnService.create_return(
        so_id=so_id,
        customer_id=customer_id,
        warehouse_id=warehouse_id,
        reason=reason,
        notes=notes
    )

    return {"ok": True, "id": header.id}


# ------------------------------------------------------------
#   3) CONFIRM RETURN
# ------------------------------------------------------------
@bp.post("/<int:so_id>/return/<int:return_id>/confirm")
@login_required
@permission_required("sales_orders.edit")
def api_confirm_sales_return(so_id, return_id):

    payload = request.get_json() or {}
    lines = payload.get("lines") or None

    try:
        header = SalesReturnService.confirm_return(return_id, lines)
        return {"ok": True, "id": header.id}

    except Exception as e:
        return {"ok": False, "error": str(e)}, 400    

# ============================================================
#   CREDIT NOTES API — FOR SALES ORDER
# ============================================================

from modules.sales_orders.models.credit_note_model import (
    CreditNoteHeader,
    CreditNoteLine
)

@bp.get("/<int:so_id>/credit-notes")
@login_required
@permission_required("sales_orders.view")
def api_list_credit_notes(so_id):

    headers = (
        CreditNoteHeader.query
        .filter_by(so_id=so_id)
        .order_by(CreditNoteHeader.id.desc())
        .all()
    )

    data = []
    for h in headers:
        data.append({
            "id": h.id,
            "status": h.status,
            "reason": h.reason,
            "notes": h.notes,
            "total_amount": h.total_amount,
            "created_at": h.created_at,
            "confirmed_at": h.confirmed_at,
            "created_by_name": h.created_by.name if h.created_by else None,
            "lines": [
                {
                    "id": l.id,
                    "item_id": l.item_id,
                    "item_name": l.item.name if l.item else None,
                    "qty": l.qty,
                    "unit_price": l.unit_price,
                    "total": l.total,
                }
                for l in h.lines
            ]
        })

    return {"ok": True, "credit_notes": data}
# ============================================================
#   CREDIT NOTES — CREATE / ADD LINES / CONFIRM  (GLOBAL /api)
# ============================================================

from modules.sales_orders.services.credit_note_service import (
    CreditNoteService
)

@full_bp.post("/credit-notes/create")
@login_required
@permission_required("sales_orders.edit")
def api_create_credit_note():

    payload = request.get_json() or {}

    from flask import g

    tenant_id   = g.current_tenant_id
    so_id       = payload.get("so_id")
    customer_id = payload.get("customer_id")
    return_id   = payload.get("return_id")
    reason      = payload.get("reason")
    notes       = payload.get("notes")

    try:
        header = CreditNoteService.create_credit_note(
            tenant_id=tenant_id,
            so_id=so_id,
            customer_id=customer_id,
            return_id=return_id,
            reason=reason,
            notes=notes
        )
        return {"ok": True, "id": header.id}

    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


@full_bp.post("/credit-notes/<int:credit_id>/add-lines")
@login_required
@permission_required("sales_orders.edit")
def api_add_credit_note_lines(credit_id):

    payload = request.get_json() or {}
    lines = payload.get("lines") or []

    try:
        CreditNoteService.add_lines(credit_id, lines)
        return {"ok": True}

    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


@full_bp.post("/credit-notes/<int:credit_id>/confirm")
@login_required
@permission_required("sales_orders.edit")
def api_confirm_credit_note(credit_id):

    try:
        CreditNoteService.confirm_credit_note(credit_id)
        return {"ok": True}

    except Exception as e:
        return {"ok": False, "error": str(e)}, 400
                
                    
# ------------------------------------------------------------
#   CLOSE SALES ORDER — إغلاق أمر البيع
# ------------------------------------------------------------
@bp.post("/<int:id>/close")
@login_required
@permission_required("sales_orders.edit")
def api_close_sales_order(id):
    from modules.sales_orders.services.workflow_service import close_sales_order

    result = close_sales_order(id)
    if not result.get("ok"):
        return result, 400

    return {"ok": True}        
# ------------------------------------------------------------
#   REOPEN SALES ORDER — إعادة فتح أمر البيع
# ------------------------------------------------------------
@bp.post("/<int:id>/reopen")
@login_required
@permission_required("sales_orders.edit")
def api_reopen_sales_order(id):
    from modules.sales_orders.services.workflow_service import reopen_sales_order

    result = reopen_sales_order(id)
    if not result.get("ok"):
        return result, 400

    return {"ok": True}    
    
        
# @bp.get("/<int:id>/fullview")
# @login_required
# @permission_required("sales_orders.view")
# def api_sales_order_fullview(id):
#     from modules.sales_orders.services.fullview_service import get_sales_order_fullview
#     return get_sales_order_fullview(id)fullview(id)        