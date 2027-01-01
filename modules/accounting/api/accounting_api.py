from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from rbac.middleware.access_control import permission_required

from modules.tenants.utils import current_tenant_id

from modules.accounting.models.accounting_models import ACCOUNT_TYPES
from modules.accounting.services.accounting_service import (
    list_accounts,
    get_account,
    create_account,
    update_account,
    delete_account,
    list_entries,
    get_entry,
    create_journal_entry,
    post_journal_entry,
    cancel_journal_entry,
    trial_balance,
    income_statement,
    balance_sheet,
)
from modules.accounting.services.posting_service import (
    post_expense_journal,
    post_sales_order_journal,
    post_purchase_receiving_journal,
    post_payroll_journal,
    post_receiving_journal,
    post_sales_return_journal,
    post_purchase_return_journal,
    post_damage_loss_journal,
)

bp = Blueprint("accounting_api", __name__, url_prefix="/api/accounting")


# ============================================================
#   دليل الحسابات
# ============================================================
@bp.get("/accounts")
@login_required
@permission_required("accounting.view")
def api_accounts():
    data = []
    for a in list_accounts():
        data.append({
            "id": a.id,
            "code": a.code,
            "name": a.name,
            "type": a.account_type,
            "type_ar": ACCOUNT_TYPES.get(a.account_type, a.account_type),
            "is_group": a.is_group,
            "parent_id": a.parent_id,
            "is_active": a.is_active,
        })
    return jsonify({"ok": True, "items": data})


@bp.post("/accounts")
@login_required
@permission_required("accounting.add")
def api_create_account():
    data = request.get_json(silent=True) or {}
    try:
        new_id = create_account({**data, "tenant_id": current_tenant_id()})
        return jsonify({"ok": True, "account": {"id": new_id}})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.put("/accounts/<int:account_id>")
@login_required
@permission_required("accounting.edit")
def api_update_account(account_id):
    data = request.get_json(silent=True) or {}
    try:
        update_account(account_id, data)
        return jsonify({"ok": True})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.delete("/accounts/<int:account_id>")
@login_required
@permission_required("accounting.delete")
def api_delete_account(account_id):
    try:
        delete_account(account_id)
        return jsonify({"ok": True})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   القيود
# ============================================================
@bp.get("/entries")
@login_required
@permission_required("accounting.view")
def api_entries():
    status = request.args.get("status") or None
    data = []
    for e in list_entries(status=status):
        data.append({
            "id": e.id,
            "entry_no": e.entry_no,
            "entry_date": e.entry_date.strftime("%Y-%m-%d"),
            "description": e.description,
            "source": e.source,
            "reference_type": e.reference_type,
            "reference_id": e.reference_id,
            "status": e.status,
            "total_debit": e.total_debit,
            "total_credit": e.total_credit,
        })
    return jsonify({"ok": True, "items": data})


@bp.post("/entries")
@login_required
@permission_required("accounting.add")
def api_create_entry():
    data = request.get_json(silent=True) or {}
    try:
        new_id = create_journal_entry(
            data={**data, "tenant_id": current_tenant_id(), "created_by": current_user.id},
            lines=data.get("lines") or [],
            auto_post=bool(data.get("auto_post", True)),
        )
        return jsonify({"ok": True, "entry": {"id": new_id}})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.post("/entries/<int:entry_id>/post")
@login_required
@permission_required("accounting.post")
def api_post_entry(entry_id):
    try:
        post_journal_entry(entry_id)
        return jsonify({"ok": True})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.post("/entries/<int:entry_id>/cancel")
@login_required
@permission_required("accounting.post")
def api_cancel_entry(entry_id):
    try:
        cancel_journal_entry(entry_id)
        return jsonify({"ok": True})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   التقارير
# ============================================================
@bp.get("/reports/trial-balance")
@login_required
@permission_required("accounting.reports")
def api_trial_balance():
    data = trial_balance(
        current_tenant_id(),
        request.args.get("start_date") or None,
        request.args.get("end_date") or None,
    )
    rows = [{k: v for k, v in r.items() if k != "account"} for r in data["rows"]]
    return jsonify({
        "ok": True,
        "rows": rows,
        "total_debit": data["total_debit"],
        "total_credit": data["total_credit"],
        "balanced": data["balanced"],
    })


@bp.get("/reports/income-statement")
@login_required
@permission_required("accounting.reports")
def api_income_statement():
    data = income_statement(
        current_tenant_id(),
        request.args.get("start_date") or None,
        request.args.get("end_date") or None,
    )
    return jsonify({
        "ok": True,
        "revenues": [{k: v for k, v in r.items() if k != "account"} for r in data["revenues"]],
        "expenses": [{k: v for k, v in r.items() if k != "account"} for r in data["expenses"]],
        "total_revenue": data["total_revenue"],
        "total_expense": data["total_expense"],
        "net_profit": data["net_profit"],
    })


@bp.get("/reports/balance-sheet")
@login_required
@permission_required("accounting.reports")
def api_balance_sheet():
    data = balance_sheet(current_tenant_id(), request.args.get("as_of") or None)
    return jsonify({"ok": True, **data})


# ============================================================
#   الترحيل اليدوي لمرجع خارجي (تشخيص/إعادة محاولة)
# ============================================================
@bp.post("/post/manual")
@login_required
@permission_required("accounting.post")
def api_manual_post():
    data = request.get_json(silent=True) or {}
    ref_type = data.get("reference_type")
    ref_id = data.get("reference_id")
    try:
        if ref_type == "expense":
            entry_id = post_expense_journal(int(ref_id))
        elif ref_type == "sales_order":
            entry_id = post_sales_order_journal(int(ref_id))
        elif ref_type == "purchase_receiving":
            entry_id = post_purchase_receiving_journal(int(ref_id))
        elif ref_type == "payroll":
            entry_id = post_payroll_journal(int(ref_id))
        elif ref_type == "receiving":
            entry_id = post_receiving_journal(int(ref_id))
        elif ref_type == "sales_return":
            entry_id = post_sales_return_journal(int(ref_id))
        elif ref_type == "purchase_return":
            entry_id = post_purchase_return_journal(int(ref_id))
        elif ref_type == "expiry_damage":
            entry_id = post_damage_loss_journal(int(ref_id))
        else:
            return jsonify({"ok": False, "error": "reference_type غير مدعوم"}), 400
        return jsonify({"ok": True, "entry_id": entry_id,
                        "created": entry_id is not None})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400
