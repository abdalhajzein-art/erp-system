from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from rbac.middleware.access_control import permission_required

from modules.tenants.utils import current_tenant_id

from modules.hr.services.hr_service import (
    list_departments,
    get_department,
    create_department,
    update_department,
    delete_department,
    list_employees,
    get_employee,
    create_employee,
    update_employee,
    delete_employee,
    list_attendance,
    upsert_attendance,
    attendance_summary,
    list_leaves,
    create_leave,
    decide_leave,
    list_payroll_runs,
    get_payroll_run,
    create_payroll_run,
    approve_payroll_run,
    mark_payroll_paid,
    delete_payroll_run,
    hr_dashboard,
)

bp = Blueprint(
    "hr",
    __name__,
    url_prefix="/hr",
    template_folder="../templates/hr",
)


# ============================================================
#   لوحة الموارد البشرية
# ============================================================
@bp.route("/")
@login_required
@permission_required("hr.view")
def index():
    s = hr_dashboard()
    if s is None:
        flash("لا توجد شركة مرتبطة بحسابك — لا يمكن فتح الموارد البشرية", "warning")
        return redirect(url_for("dashboard.index"))

    return render_template("hr/index.html", s=s)


# ============================================================
#   الأقسام
# ============================================================
@bp.route("/departments")
@login_required
@permission_required("hr.view")
def departments():
    depts = list_departments()
    counts = {d.id: len(d.employees) for d in depts}
    return render_template("hr/departments.html", departments=depts, counts=counts)


@bp.route("/departments/add", methods=["GET", "POST"])
@login_required
@permission_required("hr.add")
def department_add():
    if request.method == "POST":
        try:
            create_department({**request.form.to_dict(),
                               "tenant_id": current_tenant_id()})
            flash("تم إضافة القسم", "success")
            return redirect(url_for("hr.departments"))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template("hr/department_form.html", department=None,
                           managers=list_employees(status="active"))


@bp.route("/departments/<int:department_id>/edit", methods=["GET", "POST"])
@login_required
@permission_required("hr.edit")
def department_edit(department_id):
    department = get_department(department_id)
    if not department:
        flash("القسم غير موجود", "danger")
        return redirect(url_for("hr.departments"))

    if request.method == "POST":
        try:
            update_department(department_id, request.form.to_dict())
            flash("تم تحديث القسم", "success")
            return redirect(url_for("hr.departments"))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template("hr/department_form.html", department=department,
                           managers=list_employees(status="active"))


@bp.route("/departments/<int:department_id>/delete", methods=["POST"])
@login_required
@permission_required("hr.delete")
def department_delete(department_id):
    try:
        delete_department(department_id)
        flash("تم حذف القسم", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("hr.departments"))


# ============================================================
#   الموظفون
# ============================================================
@bp.route("/employees")
@login_required
@permission_required("hr.view")
def employees():
    status = request.args.get("status") or None
    department_id = request.args.get("department_id") or None
    search = request.args.get("search") or None

    emps = list_employees(status=status, department_id=department_id, search=search)
    return render_template(
        "hr/employees.html",
        employees=emps,
        departments=list_departments(),
        status=status,
        department_id=department_id,
        search=search,
    )


@bp.route("/employees/add", methods=["GET", "POST"])
@login_required
@permission_required("hr.add")
def employee_add():
    if request.method == "POST":
        try:
            create_employee({**request.form.to_dict(),
                             "tenant_id": current_tenant_id()})
            flash("تم إضافة الموظف", "success")
            return redirect(url_for("hr.employees"))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template(
        "hr/employee_form.html",
        employee=None,
        departments=list_departments(),
    )


@bp.route("/employees/<int:employee_id>")
@login_required
@permission_required("hr.view")
def employee_detail(employee_id):
    employee = get_employee(employee_id)
    if not employee:
        flash("الموظف غير موجود", "danger")
        return redirect(url_for("hr.employees"))

    attendance = (
        list_attendance(employee_id=employee_id)[:10]
    )
    leaves = list_leaves(employee_id=employee_id)[:10]

    return render_template(
        "hr/employee_detail.html",
        employee=employee,
        attendance=attendance,
        leaves=leaves,
    )


@bp.route("/employees/<int:employee_id>/edit", methods=["GET", "POST"])
@login_required
@permission_required("hr.edit")
def employee_edit(employee_id):
    employee = get_employee(employee_id)
    if not employee:
        flash("الموظف غير موجود", "danger")
        return redirect(url_for("hr.employees"))

    if request.method == "POST":
        try:
            update_employee(employee_id, request.form.to_dict())
            flash("تم تحديث بيانات الموظف", "success")
            return redirect(url_for("hr.employee_detail", employee_id=employee_id))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template(
        "hr/employee_form.html",
        employee=employee,
        departments=list_departments(),
    )


@bp.route("/employees/<int:employee_id>/delete", methods=["POST"])
@login_required
@permission_required("hr.delete")
def employee_delete(employee_id):
    try:
        delete_employee(employee_id)
        flash("تم حذف الموظف", "success")
        return redirect(url_for("hr.employees"))
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for("hr.employee_detail", employee_id=employee_id))


# ============================================================
#   الحضور
# ============================================================
@bp.route("/attendance")
@login_required
@permission_required("hr.attendance.view")
def attendance():
    from datetime import date as _date
    target_date = request.args.get("date") or str(_date.today())

    records = list_attendance(target_date=target_date)
    employees = list_employees(status="active")

    present_ids = {r.employee_id for r in records}

    summary = attendance_summary(start_date=target_date, end_date=target_date)

    return render_template(
        "hr/attendance.html",
        records=records,
        employees=employees,
        target_date=target_date,
        present_ids=present_ids,
        summary=summary,
    )


@bp.route("/attendance/save", methods=["POST"])
@login_required
@permission_required("hr.attendance.edit")
def attendance_save():
    try:
        upsert_attendance({
            **request.form.to_dict(),
            "tenant_id": current_tenant_id(),
        })
        flash("تم تسجيل الحضور", "success")
    except ValueError as e:
        flash(str(e), "danger")

    return redirect(url_for("hr.attendance", date=request.form.get("date")))


# ============================================================
#   الإجازات
# ============================================================
@bp.route("/leaves")
@login_required
@permission_required("hr.leaves.view")
def leaves():
    status = request.args.get("status") or None
    items = list_leaves(status=status)
    return render_template("hr/leaves.html", leaves=items, status=status)


@bp.route("/leaves/add", methods=["GET", "POST"])
@login_required
@permission_required("hr.leaves.view")
def leave_add():
    if request.method == "POST":
        try:
            create_leave({**request.form.to_dict(),
                          "tenant_id": current_tenant_id()})
            flash("تم تسجيل طلب الإجازة", "success")
            return redirect(url_for("hr.leaves"))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template(
        "hr/leave_form.html",
        employees=list_employees(status="active"),
    )


@bp.route("/leaves/<int:leave_id>/decide", methods=["POST"])
@login_required
@permission_required("hr.leaves.approve")
def leave_decide(leave_id):
    decision = request.form.get("decision")
    try:
        decide_leave(leave_id, decision, decided_by=current_user.id)
        flash("تم تحديث حالة الإجازة", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("hr.leaves"))


# ============================================================
#   الرواتب
# ============================================================
@bp.route("/payroll")
@login_required
@permission_required("hr.payroll.view")
def payroll():
    runs = list_payroll_runs()
    return render_template("hr/payroll.html", runs=runs)


@bp.route("/payroll/create", methods=["POST"])
@login_required
@permission_required("hr.payroll.run")
def payroll_create():
    year = request.form.get("period_year")
    month = request.form.get("period_month")
    try:
        run_id = create_payroll_run(year, month, created_by=current_user.id)
        flash("تم توليد مسير الرواتب — راجعه ثم اعتمده", "success")
        return redirect(url_for("hr.payroll_detail", run_id=run_id))
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("hr.payroll"))


@bp.route("/payroll/<int:run_id>")
@login_required
@permission_required("hr.payroll.view")
def payroll_detail(run_id):
    run = get_payroll_run(run_id)
    if not run:
        flash("المسير غير موجود", "danger")
        return redirect(url_for("hr.payroll"))

    return render_template("hr/payroll_detail.html", run=run)


@bp.route("/payroll/<int:run_id>/approve", methods=["POST"])
@login_required
@permission_required("hr.payroll.approve")
def payroll_approve(run_id):
    try:
        approve_payroll_run(run_id, approved_by=current_user.id)
        run = get_payroll_run(run_id)
        if run and run.journal_entry_id:
            flash(
                f"تم اعتماد المسير وترحيل القيد المحاسبي رقم {run.journal_entry.entry_no}",
                "success",
            )
        else:
            flash("تم اعتماد المسير (لم يُنشأ قيد محاسبي)", "warning")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("hr.payroll_detail", run_id=run_id))


@bp.route("/payroll/<int:run_id>/mark-paid", methods=["POST"])
@login_required
@permission_required("hr.payroll.approve")
def payroll_mark_paid(run_id):
    try:
        mark_payroll_paid(run_id)
        flash("تم تسجيل المسير كمدفوع", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("hr.payroll_detail", run_id=run_id))


@bp.route("/payroll/<int:run_id>/delete", methods=["POST"])
@login_required
@permission_required("hr.payroll.run")
def payroll_delete(run_id):
    try:
        delete_payroll_run(run_id)
        flash("تم حذف مسودة المسير", "success")
        return redirect(url_for("hr.payroll"))
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for("hr.payroll_detail", run_id=run_id))
