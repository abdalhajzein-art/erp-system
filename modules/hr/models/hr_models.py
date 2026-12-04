from datetime import datetime
from extensions import db


# ============================================================
#   خرائط التسميات العربية
# ============================================================

DEPARTMENT_STATUS = {"active": "نشط"}


class Department(db.Model):
    """الأقسام التنظيمية للشركة"""
    __tablename__ = "hr_departments"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi-Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), nullable=True)

    description = db.Column(db.Text, nullable=True)

    # مدير القسم — بدون قيد FK مقابل لتجنب علاقة دائرية مع hr_employees
    # (الرابط منطقي فقط، والحلقة كانت تكسر ترتيب إنشاء/حذف الجداول)
    manager_id = db.Column(db.Integer, nullable=True)
    manager = db.relationship(
        "Employee",
        primaryjoin="Department.manager_id == Employee.id",
        foreign_keys=[manager_id],
        backref="managed_departments",
    )

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    def __repr__(self):
        return f"<Department {self.name}>"


class Employee(db.Model):
    """الموظفون"""
    __tablename__ = "hr_employees"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi-Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    employee_code = db.Column(db.String(20), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)

    national_id = db.Column(db.String(30), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    address = db.Column(db.String(255), nullable=True)

    birth_date = db.Column(db.Date, nullable=True)
    hire_date = db.Column(db.Date, nullable=True)
    termination_date = db.Column(db.Date, nullable=True)

    department_id = db.Column(
        db.Integer, db.ForeignKey("hr_departments.id"), nullable=True
    )
    department = db.relationship(
        "Department", backref="employees", foreign_keys=[department_id]
    )

    position = db.Column(db.String(100), nullable=True)

    base_salary = db.Column(db.Float, default=0.0)

    # active / on_leave / terminated
    status = db.Column(db.String(20), default="active", index=True)

    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    STATUS_AR = {
        "active": "على رأس العمل",
        "on_leave": "في إجازة",
        "terminated": "منتهي الخدمة",
    }

    @property
    def status_ar(self):
        return self.STATUS_AR.get(self.status, self.status)

    def __repr__(self):
        return f"<Employee {self.employee_code} - {self.full_name}>"


class AttendanceRecord(db.Model):
    """سجلات الحضور والغياب اليومية"""
    __tablename__ = "hr_attendance"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi-Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    employee_id = db.Column(
        db.Integer, db.ForeignKey("hr_employees.id"), nullable=False, index=True
    )
    employee = db.relationship("Employee", backref="attendance_records")

    date = db.Column(db.Date, nullable=False, index=True)

    check_in = db.Column(db.Time, nullable=True)
    check_out = db.Column(db.Time, nullable=True)

    # present / absent / late / leave / holiday
    status = db.Column(db.String(20), default="present")

    notes = db.Column(db.String(255), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint(
            "employee_id", "date", name="uq_attendance_employee_date"
        ),
    )

    STATUS_AR = {
        "present": "حاضر",
        "absent": "غائب",
        "late": "متأخر",
        "leave": "إجازة",
        "holiday": "عطلة",
    }

    @property
    def status_ar(self):
        return self.STATUS_AR.get(self.status, self.status)

    def __repr__(self):
        return f"<Attendance emp={self.employee_id} {self.date} [{self.status}]>"


class LeaveRequest(db.Model):
    """طلبات الإجازات"""
    __tablename__ = "hr_leaves"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi-Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    employee_id = db.Column(
        db.Integer, db.ForeignKey("hr_employees.id"), nullable=False, index=True
    )
    employee = db.relationship("Employee", backref="leave_requests")

    # annual / sick / unpaid / emergency
    leave_type = db.Column(db.String(20), default="annual")

    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    days = db.Column(db.Float, default=0)

    reason = db.Column(db.String(255), nullable=True)

    # pending / approved / rejected
    status = db.Column(db.String(20), default="pending", index=True)

    decided_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    TYPE_AR = {
        "annual": "سنوية",
        "sick": "مرضية",
        "unpaid": "بدون راتب",
        "emergency": "طارئة",
    }

    STATUS_AR = {
        "pending": "قيد المراجعة",
        "approved": "موافقة",
        "rejected": "مرفوضة",
    }

    @property
    def type_ar(self):
        return self.TYPE_AR.get(self.leave_type, self.leave_type)

    @property
    def status_ar(self):
        return self.STATUS_AR.get(self.status, self.status)

    def __repr__(self):
        return f"<LeaveRequest emp={self.employee_id} {self.start_date} [{self.status}]>"


class PayrollRun(db.Model):
    """مسير رواتب شهر كامل"""
    __tablename__ = "hr_payroll_runs"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi-Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    period_year = db.Column(db.Integer, nullable=False)
    period_month = db.Column(db.Integer, nullable=False)

    # draft / approved / paid
    status = db.Column(db.String(20), default="draft", index=True)

    total_gross = db.Column(db.Float, default=0.0)
    total_deductions = db.Column(db.Float, default=0.0)
    total_net = db.Column(db.Float, default=0.0)

    # 🔗 الربط مع المحاسبة — القيد الناتج عن اعتماد المسير
    journal_entry_id = db.Column(
        db.Integer, db.ForeignKey("acc_journal_entries.id"), nullable=True
    )
    journal_entry = db.relationship("JournalEntry", foreign_keys=[journal_entry_id])

    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    items = db.relationship(
        "PayrollItem", backref="run", cascade="all, delete-orphan", lazy="joined"
    )

    STATUS_AR = {
        "draft": "مسودة",
        "approved": "معتمد",
        "paid": "مدفوع",
    }

    @property
    def status_ar(self):
        return self.STATUS_AR.get(self.status, self.status)

    @property
    def period_label(self):
        try:
            return f"{self.period_year} / {self.period_month:02d}"
        except Exception:
            return f"{self.period_year} / {self.period_month}"

    def __repr__(self):
        return f"<PayrollRun {self.period_label} [{self.status}]>"


class PayrollItem(db.Model):
    """سطر راتب لموظف واحد داخل مسير"""
    __tablename__ = "hr_payroll_items"

    id = db.Column(db.Integer, primary_key=True)

    run_id = db.Column(
        db.Integer,
        db.ForeignKey("hr_payroll_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    employee_id = db.Column(
        db.Integer, db.ForeignKey("hr_employees.id"), nullable=False
    )
    employee = db.relationship("Employee", lazy="joined")

    base_salary = db.Column(db.Float, default=0.0)
    allowances = db.Column(db.Float, default=0.0)       # بدلات ومكافآت
    deductions = db.Column(db.Float, default=0.0)       # خصومات (غياب/سلف)

    @property
    def gross(self):
        return round((self.base_salary or 0) + (self.allowances or 0), 2)

    @property
    def net(self):
        return round(self.gross - (self.deductions or 0), 2)

    def __repr__(self):
        return f"<PayrollItem run={self.run_id} emp={self.employee_id}>"
