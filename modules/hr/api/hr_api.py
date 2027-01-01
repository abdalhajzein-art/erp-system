from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from rbac.middleware.access_control import permission_required

from modules.tenants.utils import current_tenant_id

from modules.hr.services.hr_service import (
    list_departments,
    list_employees,
    get_employee,
    create_employee,
    update_employee,
    list_attendance,
    upsert_attendance,
    list_leaves,
    create_leave,
    decide_leave,
    list_payroll_runs,
    get_payroll_run,
    create_payroll_run,
    approve_payroll_run,
    hr_dashboard,
)

bp = Blueprint("hr_api", __name__, url_prefix="/api/hr")


# ============================================================
#   الأقسام
# ============================================================
@bp.get("/departments")
@login_required
@permission_required("hr.view")
def api_departments():
    data = [{
        "id": d.id,
        "name": d.name,
        "code": d.code,
        "description": d.description,
        "employees_count": len(d.employees),
        "manager": d.manager.full_name if d.manager else None,
    } for d in list_departments()]
    return jsonify({"ok": True, "items": data})


# ============================================================
#   الموظفون
# ============================================================
@bp.get("/employees")
@login_required
@permission_required("hr.view")
def api_employees():
    data = []
    for e in list_employees(
        status=request.args.get("status") or None,
        department_id=request.args.get("department_id") or None,
        search=request.args.get("search") or None,
    ):
        data.append({
            "id": e.id,
            "employee_code": e.employee_code,
            "full_name": e.full_name,
            "position": e.position,
            "department": e.department.name if e.department else None,
            "status": e.status,
            "status_ar": e.status_ar,
            "phone": e.phone,
            "base_salary": e.base_salary,
            "hire_date": e.hire_date.strftime("%Y-%m-%d") if e.hire_date else None,
        })
    return jsonify({"ok": True, "items": data})


@bp.get("/employees/<int:employee_id>")
@login_required
@permission_required("hr.view")
def api_employee_details(employee_id):
    e = get_employee(employee_id, current_tenant_id())
    if not e:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "employee": {
        "id": e.id,
        "employee_code": e.employee_code,
        "full_name": e.full_name,
        "position": e.position,
        "department": e.department.name if e.department else None,
        "status": e.status,
        "base_salary": e.base_salary,
        "phone": e.phone,
        "email": e.email,
        "hire_date": e.hire_date.strftime("%Y-%m-%d") if e.hire_date else None,
    }})


@bp.post("/employees")
@login_required
@permission_required("hr.add")
def api_create_employee():
    data = request.get_json(silent=True) or {}
    try:
        new_id = create_employee({**data, "tenant_id": current_tenant_id()})
        return jsonify({"ok": True, "employee": {"id": new_id}})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.put("/employees/<int:employee_id>")
@login_required
@permission_required("hr.edit")
def api_update_employee(employee_id):
    data = request.get_json(silent=True) or {}
    try:
        update_employee(employee_id, data)
        return jsonify({"ok": True})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   الحضور
# ============================================================
@bp.get("/attendance")
@login_required
@permission_required("hr.attendance.view")
def api_attendance():
    target_date = request.args.get("date") or None
    data = [{
        "id": r.id,
        "employee_id": r.employee_id,
        "employee": r.employee.full_name if r.employee else None,
        "date": r.date.strftime("%Y-%m-%d"),
        "check_in": r.check_in.strftime("%H:%M") if r.check_in else None,
        "check_out": r.check_out.strftime("%H:%M") if r.check_out else None,
        "status": r.status,
        "status_ar": r.status_ar,
    } for r in list_attendance(target_date=target_date)]
    return jsonify({"ok": True, "items": data})


@bp.post("/attendance")
@login_required
@permission_required("hr.attendance.edit")
def api_upsert_attendance():
    data = request.get_json(silent=True) or {}
    try:
        rec_id = upsert_attendance({**data, "tenant_id": current_tenant_id()})
        return jsonify({"ok": True, "record": {"id": rec_id}})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   الإجازات
# ============================================================
@bp.get("/leaves")
@login_required
@permission_required("hr.leaves.view")
def api_leaves():
    data = [{
        "id": l.id,
        "employee": l.employee.full_name if l.employee else None,
        "leave_type": l.leave_type,
        "type_ar": l.type_ar,
        "start_date": l.start_date.strftime("%Y-%m-%d"),
        "end_date": l.end_date.strftime("%Y-%m-%d"),
        "days": l.days,
        "status": l.status,
        "status_ar": l.status_ar,
    } for l in list_leaves(status=request.args.get("status") or None)]
    return jsonify({"ok": True, "items": data})


@bp.post("/leaves")
@login_required
@permission_required("hr.leaves.view")
def api_create_leave():
    data = request.get_json(silent=True) or {}
    try:
        new_id = create_leave({**data, "tenant_id": current_tenant_id()})
        return jsonify({"ok": True, "leave": {"id": new_id}})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.post("/leaves/<int:leave_id>/decide")
@login_required
@permission_required("hr.leaves.approve")
def api_decide_leave(leave_id):
    decision = (request.get_json(silent=True) or {}).get("decision")
    try:
        decide_leave(leave_id, decision, decided_by=current_user.id)
        return jsonify({"ok": True})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   الرواتب
# ============================================================
@bp.get("/payroll")
@login_required
@permission_required("hr.payroll.view")
def api_payroll():
    data = [{
        "id": r.id,
        "period": r.period_label,
        "status": r.status,
        "status_ar": r.status_ar,
        "total_gross": r.total_gross,
        "total_deductions": r.total_deductions,
        "total_net": r.total_net,
        "journal_entry_id": r.journal_entry_id,
        "items_count": len(r.items),
    } for r in list_payroll_runs()]
    return jsonify({"ok": True, "items": data})


@bp.post("/payroll")
@login_required
@permission_required("hr.payroll.run")
def api_create_payroll():
    data = request.get_json(silent=True) or {}
    try:
        run_id = create_payroll_run(
            data.get("period_year"), data.get("period_month"),
            created_by=current_user.id,
        )
        return jsonify({"ok": True, "run": {"id": run_id}})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.post("/payroll/<int:run_id>/approve")
@login_required
@permission_required("hr.payroll.approve")
def api_approve_payroll(run_id):
    try:
        approve_payroll_run(run_id, approved_by=current_user.id)
        run = get_payroll_run(run_id)
        return jsonify({"ok": True, "journal_entry_id": run.journal_entry_id if run else None})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.get("/dashboard")
@login_required
@permission_required("hr.view")
def api_dashboard():
    s = hr_dashboard()
    if s is None:
        return jsonify({"ok": False, "error": "no_tenant"}), 400
    s["dept_distribution"] = [
        {"name": n, "count": c} for n, c in s["dept_distribution"]
    ]
    if s.get("last_run"):
        s["last_run"] = {
            "id": s["last_run"].id,
            "period": s["last_run"].period_label,
            "status": s["last_run"].status,
            "total_net": s["last_run"].total_net,
        }
    return jsonify({"ok": True, **s})
