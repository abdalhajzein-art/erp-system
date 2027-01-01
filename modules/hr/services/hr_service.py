# -*- coding: utf-8 -*-
"""
خدمات الموارد البشرية — أقسام، موظفون، حضور، إجازات، رواتب
+ الربط مع المحاسبة عند اعتماد مسير الرواتب.
"""
from datetime import datetime, date, timedelta
from calendar import monthrange
from extensions import db
from sqlalchemy import func

from modules.hr.models.hr_models import (
    Department,
    Employee,
    AttendanceRecord,
    LeaveRequest,
    PayrollRun,
    PayrollItem,
)
from modules.tenants.utils import current_tenant_id


# ============================================================
#   أدوات مساعدة
# ============================================================

def _parse_date(value, default=None):
    if not value or str(value).strip() in ("", "None"):
        return default
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return default


def _to_float(value, default=0.0):
    try:
        return round(float(value or 0), 2)
    except (TypeError, ValueError):
        return default


def _emp_code(tenant_id):
    """توليد رمز موظف تسلسلي EMP-0001"""
    count = Employee.query.filter_by(tenant_id=tenant_id).count()
    while True:
        candidate = f"EMP-{count + 1:04d}"
        if not Employee.query.filter_by(tenant_id=tenant_id, employee_code=candidate).first():
            return candidate
        count += 1


# ============================================================
#   الأقسام — CRUD
# ============================================================

def list_departments():
    return Department.query.order_by(Department.name.asc()).all()


def get_department(department_id):
    return db.session.get(Department, department_id)


def create_department(data):
    tenant_id = data.get("tenant_id") or current_tenant_id()
    if not tenant_id:
        raise ValueError("لا توجد شركة مرتبطة بالجلسة")

    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("اسم القسم مطلوب")

    if Department.query.filter_by(tenant_id=tenant_id, name=name).first():
        raise ValueError(f"يوجد قسم بهذا الاسم: {name}")

    dept = Department(
        tenant_id=int(tenant_id),
        name=name,
        code=(data.get("code") or "").strip() or None,
        description=(data.get("description") or "").strip() or None,
        manager_id=data.get("manager_id") or None,
    )
    db.session.add(dept)
    db.session.commit()
    return dept.id


def update_department(department_id, data):
    dept = get_department(department_id)
    if not dept:
        raise ValueError("القسم غير موجود")

    name = (data.get("name") or dept.name).strip()
    clash = Department.query.filter(
        Department.tenant_id == dept.tenant_id,
        Department.name == name,
        Department.id != dept.id,
    ).first()
    if clash:
        raise ValueError(f"يوجد قسم آخر بهذا الاسم: {name}")

    dept.name = name
    dept.code = (data.get("code") or dept.code or "").strip() or None
    dept.description = data.get("description") or dept.description
    dept.manager_id = data.get("manager_id") or dept.manager_id
    db.session.commit()
    return True


def delete_department(department_id):
    dept = get_department(department_id)
    if not dept:
        raise ValueError("القسم غير موجود")

    if Employee.query.filter_by(department_id=department_id).count() > 0:
        raise ValueError("لا يمكن حذف قسم فيه موظفون — انقلهم أولاً")

    db.session.delete(dept)
    db.session.commit()
    return True


# ============================================================
#   الموظفون — CRUD
# ============================================================

def list_employees(status=None, department_id=None, search=None):
    tenant_id = current_tenant_id()
    if tenant_id is None:
        return []

    q = Employee.query.filter_by(tenant_id=tenant_id)
    if status:
        q = q.filter(Employee.status == status)
    if department_id:
        q = q.filter(Employee.department_id == int(department_id))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            db.or_(
                Employee.full_name.ilike(like),
                Employee.employee_code.ilike(like),
                Employee.phone.ilike(like),
                Employee.position.ilike(like),
            )
        )
    return q.order_by(Employee.employee_code.asc()).all()


def get_employee(employee_id, tenant_id=None):
    tenant_id = tenant_id or current_tenant_id()
    if tenant_id is None:
        return None
    return Employee.query.filter_by(id=employee_id, tenant_id=tenant_id).first()


def create_employee(data):
    tenant_id = data.get("tenant_id") or current_tenant_id()
    if not tenant_id:
        raise ValueError("لا توجد شركة مرتبطة بالجلسة")

    full_name = (data.get("full_name") or "").strip()
    if not full_name:
        raise ValueError("اسم الموظف مطلوب")

    employee_code = (data.get("employee_code") or "").strip() or _emp_code(tenant_id)
    if Employee.query.filter_by(tenant_id=tenant_id, employee_code=employee_code).first():
        raise ValueError(f"رمز الموظف {employee_code} مستخدم مسبقاً")

    national_id = (data.get("national_id") or "").strip()
    if national_id and Employee.query.filter_by(
        tenant_id=tenant_id, national_id=national_id
    ).first():
        raise ValueError("يوجد موظف بنفس الرقم الوطني")

    emp = Employee(
        tenant_id=int(tenant_id),
        employee_code=employee_code,
        full_name=full_name,
        national_id=national_id or None,
        phone=(data.get("phone") or "").strip() or None,
        email=(data.get("email") or "").strip() or None,
        address=(data.get("address") or "").strip() or None,
        birth_date=_parse_date(data.get("birth_date")),
        hire_date=_parse_date(data.get("hire_date"), default=date.today()),
        department_id=data.get("department_id") or None,
        position=(data.get("position") or "").strip() or None,
        base_salary=_to_float(data.get("base_salary")),
        status=(data.get("status") or "active").strip(),
        notes=(data.get("notes") or "").strip() or None,
    )
    db.session.add(emp)
    db.session.commit()
    return emp.id


def update_employee(employee_id, data):
    emp = get_employee(employee_id, current_tenant_id())
    if not emp:
        raise ValueError("الموظف غير موجود")

    if (data.get("full_name") or emp.full_name).strip():
        emp.full_name = (data.get("full_name") or emp.full_name).strip()

    if data.get("employee_code"):
        code = data["employee_code"].strip()
        clash = Employee.query.filter(
            Employee.tenant_id == emp.tenant_id,
            Employee.employee_code == code,
            Employee.id != emp.id,
        ).first()
        if clash:
            raise ValueError(f"رمز الموظف {code} مستخدم مسبقاً")
        emp.employee_code = code

    emp.national_id = (data.get("national_id") or emp.national_id or "").strip() or None
    emp.phone = (data.get("phone") or emp.phone or "").strip() or None
    emp.email = (data.get("email") or emp.email or "").strip() or None
    emp.address = (data.get("address") or emp.address or "").strip() or None
    emp.birth_date = _parse_date(data.get("birth_date"), default=emp.birth_date)
    emp.hire_date = _parse_date(data.get("hire_date"), default=emp.hire_date)
    emp.termination_date = _parse_date(data.get("termination_date"), default=emp.termination_date)
    emp.department_id = data.get("department_id") or None
    emp.position = (data.get("position") or emp.position or "").strip() or None
    emp.base_salary = _to_float(data.get("base_salary"), default=emp.base_salary or 0)
    emp.status = (data.get("status") or emp.status).strip()
    emp.notes = data.get("notes") or emp.notes

    db.session.commit()
    return True


def delete_employee(employee_id):
    emp = get_employee(employee_id, current_tenant_id())
    if not emp:
        raise ValueError("الموظف غير موجود")

    if PayrollItem.query.filter_by(employee_id=employee_id).count() > 0:
        raise ValueError("للموظف سجل رواتب — استخدم إنهاء الخدمة بدل الحذف")

    db.session.delete(emp)
    db.session.commit()
    return True


# ============================================================
#   الحضور
# ============================================================

def list_attendance(target_date=None, employee_id=None):
    tenant_id = current_tenant_id()
    if tenant_id is None:
        return []

    q = AttendanceRecord.query.filter_by(tenant_id=tenant_id)
    if target_date:
        q = q.filter(AttendanceRecord.date == target_date)
    if employee_id:
        q = q.filter(AttendanceRecord.employee_id == int(employee_id))
    return q.order_by(AttendanceRecord.date.desc(), AttendanceRecord.employee_id.asc()).all()


def _parse_time(value):
    if not value or str(value).strip() in ("", "None"):
        return None
    v = str(value).strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(v, fmt).time()
        except ValueError:
            continue
    return None


def upsert_attendance(data):
    """تسجيل/تحديث حضور موظف ليوم واحد (سطر واحد لكل موظف يومياً)"""
    tenant_id = data.get("tenant_id") or current_tenant_id()
    if not tenant_id:
        raise ValueError("لا توجد شركة مرتبطة بالجلسة")

    employee_id = data.get("employee_id")
    if not employee_id:
        raise ValueError("الموظف مطلوب")

    target_date = _parse_date(data.get("date"), default=date.today())
    status = (data.get("status") or "present").strip()

    rec = AttendanceRecord.query.filter_by(
        employee_id=int(employee_id), date=target_date
    ).first()

    if rec is None:
        rec = AttendanceRecord(
            tenant_id=int(tenant_id),
            employee_id=int(employee_id),
            date=target_date,
        )
        db.session.add(rec)

    rec.status = status
    rec.check_in = _parse_time(data.get("check_in"))
    rec.check_out = _parse_time(data.get("check_out"))
    rec.notes = (data.get("notes") or "").strip() or None

    # "متأخر" يُحسب تلقائياً إذا دخلت 9:15 صباحاً أو بعدها (قبل الظهر)
    if status == "present" and rec.check_in:
        threshold = datetime.strptime("09:15", "%H:%M").time()
        if threshold < rec.check_in < datetime.strptime("12:00", "%H:%M").time():
            rec.status = "late"

    db.session.commit()
    return rec.id


def attendance_summary(start_date=None, end_date=None):
    """ملخص الحضور حسب الحالة خلال فترة"""
    q = db.session.query(
        AttendanceRecord.status,
        func.count(AttendanceRecord.id),
    )
    if start_date:
        q = q.filter(AttendanceRecord.date >= start_date)
    if end_date:
        q = q.filter(AttendanceRecord.date <= end_date)

    rows = q.group_by(AttendanceRecord.status).all()
    return {status: count for status, count in rows}


# ============================================================
#   الإجازات
# ============================================================

def list_leaves(status=None, employee_id=None):
    tenant_id = current_tenant_id()
    if tenant_id is None:
        return []

    q = LeaveRequest.query.filter_by(tenant_id=tenant_id)
    if status:
        q = q.filter(LeaveRequest.status == status)
    if employee_id:
        q = q.filter(LeaveRequest.employee_id == int(employee_id))
    return q.order_by(LeaveRequest.created_at.desc()).all()


def create_leave(data):
    tenant_id = data.get("tenant_id") or current_tenant_id()
    if not tenant_id:
        raise ValueError("لا توجد شركة مرتبطة بالجلسة")

    employee_id = data.get("employee_id")
    if not employee_id:
        raise ValueError("الموظف مطلوب")

    start_date = _parse_date(data.get("start_date"))
    end_date = _parse_date(data.get("end_date"))
    if not start_date or not end_date:
        raise ValueError("تواريخ بداية ونهاية الإجازة مطلوبة")
    if end_date < start_date:
        raise ValueError("تاريخ النهاية قبل البداية")

    days = (end_date - start_date).days + 1

    # منع تداخل إجازة موافقة لنفس الموظف
    overlapping = LeaveRequest.query.filter(
        LeaveRequest.employee_id == int(employee_id),
        LeaveRequest.status.in_(["approved", "pending"]),
        LeaveRequest.start_date <= end_date,
        LeaveRequest.end_date >= start_date,
    ).first()
    if overlapping:
        raise ValueError("للموظف إجازة متداخلة في نفس الفترة")

    leave = LeaveRequest(
        tenant_id=int(tenant_id),
        employee_id=int(employee_id),
        leave_type=(data.get("leave_type") or "annual").strip(),
        start_date=start_date,
        end_date=end_date,
        days=days,
        reason=(data.get("reason") or "").strip() or None,
        status="pending",
    )
    db.session.add(leave)
    db.session.commit()
    return leave.id


def decide_leave(leave_id, decision, decided_by=None):
    """اعتماد أو رفض طلب إجازة — الاعتماد يحدّث حالة الموظف"""
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        raise ValueError("الطلب غير موجود")
    if leave.status != "pending":
        raise ValueError("الطلب تمت مراجعته مسبقاً")

    if decision not in ("approved", "rejected"):
        raise ValueError("قرار غير صحيح")

    leave.status = decision
    leave.decided_by = decided_by
    leave.decided_at = datetime.utcnow()

    if decision == "approved":
        emp = db.session.get(Employee, leave.employee_id)
        if emp and leave.leave_type != "unpaid":
            # الإجازة المدفوعة تبقي الموظف "في إجازة" طوال الفترة
            today = date.today()
            if leave.start_date <= today <= leave.end_date:
                emp.status = "on_leave"

    db.session.commit()
    return True


# ============================================================
#   الرواتب — إنشاء مسير + اعتماد (مع الترحيل المحاسبي)
# ============================================================

def list_payroll_runs():
    return PayrollRun.query.order_by(
        PayrollRun.period_year.desc(), PayrollRun.period_month.desc()
    ).all()


def get_payroll_run(run_id):
    return db.session.get(PayrollRun, run_id)


def create_payroll_run(year, month, created_by=None):
    """
    توليد مسير رواتب لشهر محدد لكل الموظفين على رأس العمل:
      الصافي = الراتب الأساسي + البدلات - الخصومات
    الخصومات تشمل خصم أيام الغياب (تُحسب من سجلات الحضور للشهر).
    """
    tenant_id = current_tenant_id()
    if not tenant_id:
        raise ValueError("لا توجد شركة مرتبطة بالجلسة")

    year, month = int(year), int(month)
    if not (1 <= month <= 12):
        raise ValueError("الشهر يجب أن يكون بين 1 و 12")

    if PayrollRun.query.filter_by(
        tenant_id=int(tenant_id), period_year=year, period_month=month
    ).first():
        raise ValueError(f"يوجد مسير رواتب للفترة {year}/{month:02d} مسبقاً")

    employees = Employee.query.filter_by(tenant_id=int(tenant_id), status="active").all()
    if not employees:
        raise ValueError("لا يوجد موظفون على رأس العمل لتوليد المسير")

    _, days_in_month = monthrange(year, month)
    month_start = date(year, month, 1)
    month_end = date(year, month, days_in_month)
    daily_rate_divisor = days_in_month  # الراتب الشهري ÷ أيام الشهر

    run = PayrollRun(
        tenant_id=int(tenant_id),
        period_year=year,
        period_month=month,
        status="draft",
        created_by=created_by,
    )
    db.session.add(run)
    db.session.flush()

    for emp in employees:
        base = float(emp.base_salary or 0)
        if base <= 0:
            continue

        # أيام الغياب غير المدفوعة في الشهر → خصم
        absent_days = (
            db.session.query(func.count(AttendanceRecord.id))
            .filter(
                AttendanceRecord.employee_id == emp.id,
                AttendanceRecord.status == "absent",
                AttendanceRecord.date >= month_start,
                AttendanceRecord.date <= month_end,
            )
            .scalar() or 0
        )
        daily_rate = base / daily_rate_divisor
        absence_deduction = round(absent_days * daily_rate, 2)

        db.session.add(PayrollItem(
            run_id=run.id,
            employee_id=emp.id,
            base_salary=round(base, 2),
            allowances=0.0,
            deductions=absence_deduction,
        ))

    db.session.flush()

    # حساب مجاميع المسير
    run.total_gross = round(sum(i.gross for i in run.items), 2)
    run.total_deductions = round(sum(i.deductions or 0 for i in run.items), 2)
    run.total_net = round(sum(i.net for i in run.items), 2)

    db.session.commit()
    return run.id


def approve_payroll_run(run_id, approved_by=None):
    """
    اعتماد المسير:
      1) يثبّت الحالة "معتمد"
      2) يولّد القيد المحاسبي (رواتب وأجور / رواتب مستحقة) عبر خدمة الترحيل
    """
    run = get_payroll_run(run_id)
    if not run:
        raise ValueError("المسير غير موجود")
    if run.status != "draft":
        raise ValueError("لا يمكن اعتماد مسير غير مسودة")

    run.status = "approved"
    db.session.commit()

    # 🔗 الربط المحاسبي — قيد رواتب تلقائي
    try:
        from modules.accounting.services.posting_service import post_payroll_journal
        entry_id = post_payroll_journal(run.id)
        if entry_id:
            run = get_payroll_run(run_id)
            run.journal_entry_id = entry_id
            db.session.commit()
    except Exception as e:
        db.session.rollback()
        run = get_payroll_run(run_id)
        run.status = "approved"
        db.session.commit()
        print(f"⚠ تعذر ترحيل قيد الرواتب: {e}")

    return True


def mark_payroll_paid(run_id):
    """تسجيل المسير كمدفوع (يصبح قابلاً للترحيل النقدي يدوياً)"""
    run = get_payroll_run(run_id)
    if not run:
        raise ValueError("المسير غير موجود")
    if run.status != "approved":
        raise ValueError("لا يمكن دفع مسير غير معتمد")

    run.status = "paid"
    db.session.commit()
    return True


def delete_payroll_run(run_id):
    run = get_payroll_run(run_id)
    if not run:
        raise ValueError("المسير غير موجود")
    if run.status != "draft":
        raise ValueError("لا يمكن حذف مسير معتمد أو مدفوع")

    db.session.delete(run)
    db.session.commit()
    return True


# ============================================================
#   لوحة المعلومات
# ============================================================

def hr_dashboard():
    tenant_id = current_tenant_id()
    if not tenant_id:
        return None

    employees_active = Employee.query.filter_by(
        tenant_id=tenant_id, status="active"
    ).count()
    employees_leave = Employee.query.filter_by(
        tenant_id=tenant_id, status="on_leave"
    ).count()
    employees_total = Employee.query.filter_by(tenant_id=tenant_id).count()
    departments_count = Department.query.filter_by(tenant_id=tenant_id).count()

    today = date.today()
    today_present = AttendanceRecord.query.filter_by(
        tenant_id=tenant_id, date=today, status="present"
    ).count()
    today_late = AttendanceRecord.query.filter_by(
        tenant_id=tenant_id, date=today, status="late"
    ).count()
    today_absent = AttendanceRecord.query.filter_by(
        tenant_id=tenant_id, date=today, status="absent"
    ).count()

    pending_leaves = LeaveRequest.query.filter_by(
        tenant_id=tenant_id, status="pending"
    ).count()

    last_run = PayrollRun.query.filter_by(tenant_id=tenant_id).order_by(
        PayrollRun.id.desc()
    ).first()

    monthly_payroll = (
        db.session.query(func.sum(PayrollItem.base_salary))
        .join(PayrollRun, PayrollItem.run_id == PayrollRun.id)
        .filter(PayrollRun.tenant_id == tenant_id, PayrollRun.status != "draft")
        .scalar() or 0
    )

    # توزيع الموظفين على الأقسام
    dept_distribution = (
        db.session.query(
            Department.name, func.count(Employee.id)
        )
        .outerjoin(Employee, Employee.department_id == Department.id)
        .filter(Department.tenant_id == tenant_id)
        .group_by(Department.name)
        .all()
    )

    return {
        "employees_total": employees_total,
        "employees_active": employees_active,
        "employees_leave": employees_leave,
        "departments_count": departments_count,
        "today_present": today_present,
        "today_late": today_late,
        "today_absent": today_absent,
        "pending_leaves": pending_leaves,
        "last_run": last_run,
        "monthly_payroll": round(float(monthly_payroll or 0), 2),
        "dept_distribution": dept_distribution,
    }
