# -*- coding: utf-8 -*-
"""
اختبارات قسم المحاسبة والموارد البشرية + الربط بين الأقسام:
- دليل الحسابات الافتراضي
- القيود اليومية (إنشاء/توازن/ترحيل)
- التقارير المالية (ميزان المراجعة / قائمة الدخل / الميزانية)
- الموظفون والأقسام والرواتب
- الربط: المصروف والمسير الرواتب يولّدان قيوداً تلقائية
"""
import pytest

from tests.conftest import make_tenant, make_user

from extensions import db


# ============================================================
#   تجهيز بيئة مشتركة
# ============================================================

@pytest.fixture()
def tenant(db):
    return make_tenant(db)


def _account(tenant_id, code):
    from modules.accounting.models.accounting_models import Account
    return Account.query.filter_by(tenant_id=tenant_id, code=code).first()


def _make_employee(db, tenant_id, name="موظف اختبار", salary=1_000_000, idx=1):
    from modules.hr.models.hr_models import Employee
    emp = Employee(
        tenant_id=tenant_id,
        employee_code=f"TST-{idx:04d}",
        full_name=name,
        base_salary=salary,
        status="active",
    )
    db.session.add(emp)
    db.session.commit()
    return emp


# ============================================================
#   1) دليل الحسابات
# ============================================================

class TestChartOfAccounts:

    def test_default_chart_created(self, app, db, tenant):
        from modules.accounting.services.accounting_service import ensure_default_accounts

        created = ensure_default_accounts(tenant.id)
        assert created is True

        # إنشاء ثانٍ idempotent — لا يكرر
        assert ensure_default_accounts(tenant.id) is False

        for code in ("1101", "1103", "1104", "2101", "3101", "4101", "5102", "5103"):
            assert _account(tenant.id, code) is not None, f"الحساب {code} مفقود"

    def test_no_duplicate_code(self, app, db, tenant):
        from modules.accounting.services.accounting_service import (
            ensure_default_accounts, create_account,
        )

        ensure_default_accounts(tenant.id)

        with pytest.raises(ValueError, match="مستخدم مسبقاً"):
            create_account({
                "tenant_id": tenant.id,
                "code": "1101",
                "name": "مكرر",
                "account_type": "asset",
                "is_group": "false",
            })


# ============================================================
#   2) القيود اليومية
# ============================================================

class TestJournalEntries:

    def _lines(self, tenant_id, debit_acc, credit_acc, amount):
        return [
            {"account_id": debit_acc.id, "debit": amount, "credit": 0},
            {"account_id": credit_acc.id, "debit": 0, "credit": amount},
        ]

    def test_create_and_post_balanced_entry(self, app, db, tenant):
        from modules.accounting.services.accounting_service import (
            ensure_default_accounts, create_journal_entry, get_entry,
        )

        ensure_default_accounts(tenant.id)
        cash = _account(tenant.id, "1101")
        capital = _account(tenant.id, "3101")

        entry_id = create_journal_entry(
            data={
                "tenant_id": tenant.id,
                "description": "قيد اختبار افتتاحي",
                "entry_date": "2026-01-01",
            },
            lines=self._lines(tenant.id, cash, capital, 500_000),
            auto_post=True,
        )

        entry = get_entry(entry_id)
        assert entry.status == "posted"
        assert entry.is_balanced
        assert entry.total_debit == 500_000
        assert entry.entry_no.startswith("JE-")

    def test_unbalanced_entry_rejected(self, app, db, tenant):
        from modules.accounting.services.accounting_service import (
            ensure_default_accounts, create_journal_entry,
        )

        ensure_default_accounts(tenant.id)
        cash = _account(tenant.id, "1101")
        capital = _account(tenant.id, "3101")

        with pytest.raises(ValueError, match="غير متوازن"):
            create_journal_entry(
                data={"tenant_id": tenant.id, "description": "خاطئ"},
                lines=[
                    {"account_id": cash.id, "debit": 100, "credit": 0},
                    {"account_id": capital.id, "debit": 0, "credit": 90},
                ],
                auto_post=True,
            )

    def test_group_account_rejected(self, app, db, tenant):
        from modules.accounting.services.accounting_service import (
            ensure_default_accounts, create_journal_entry,
        )

        ensure_default_accounts(tenant.id)
        assets = _account(tenant.id, "1")  # حساب تجميعي
        cash = _account(tenant.id, "1101")

        with pytest.raises(ValueError, match="تجميعي"):
            create_journal_entry(
                data={"tenant_id": tenant.id, "description": "خطأ"},
                lines=[
                    {"account_id": assets.id, "debit": 100, "credit": 0},
                    {"account_id": cash.id, "debit": 0, "credit": 100},
                ],
                auto_post=True,
            )

    def test_cancel_posted_entry(self, app, db, tenant):
        from modules.accounting.services.accounting_service import (
            ensure_default_accounts, create_journal_entry,
            cancel_journal_entry, get_entry,
        )

        ensure_default_accounts(tenant.id)
        cash = _account(tenant.id, "1101")
        capital = _account(tenant.id, "3101")

        entry_id = create_journal_entry(
            data={"tenant_id": tenant.id, "description": "سيُلغى"},
            lines=self._lines(tenant.id, cash, capital, 1_000),
            auto_post=True,
        )

        cancel_journal_entry(entry_id)
        assert get_entry(entry_id).status == "cancelled"


# ============================================================
#   3) التقارير المالية
# ============================================================

class TestFinancialReports:

    def test_reports_after_entries(self, app, db, tenant):
        from modules.accounting.services.accounting_service import (
            ensure_default_accounts, create_journal_entry,
            trial_balance, income_statement, balance_sheet,
        )

        ensure_default_accounts(tenant.id)
        cash = _account(tenant.id, "1101")
        capital = _account(tenant.id, "3101")
        revenue = _account(tenant.id, "4101")
        expense = _account(tenant.id, "5102")

        # رأس مال 100k + إيراد 30k + مصروف 10k
        for lines in (
            self._l(cash, capital, 100_000),
            self._l(cash, revenue, 30_000),
            self._l(expense, cash, 10_000),
        ):
            create_journal_entry(
                data={"tenant_id": tenant.id, "description": "تقرير"},
                lines=lines, auto_post=True,
            )

        tb = trial_balance(tenant.id)
        assert tb["balanced"] is True
        assert tb["total_debit"] == 140_000

        inc = income_statement(tenant.id)
        assert inc["total_revenue"] == 30_000
        assert inc["total_expense"] == 10_000
        assert inc["net_profit"] == 20_000

        bs = balance_sheet(tenant.id)
        # أصول (نقدية 120k) = خصوم (0) + حقوق ملكية (رأس مال 100k + ربح 20k)
        assert bs["total_assets"] == 120_000
        assert bs["balanced"] is True

    @staticmethod
    def _l(debit_acc, credit_acc, amount):
        return [
            {"account_id": debit_acc.id, "debit": amount, "credit": 0},
            {"account_id": credit_acc.id, "debit": 0, "credit": amount},
        ]


# ============================================================
#   4) الموارد البشرية
# ============================================================

class TestHR:

    def test_department_crud(self, app, db, tenant):
        from modules.hr.services.hr_service import (
            create_department, list_departments, update_department,
        )

        dept_id = create_department({
            "tenant_id": tenant.id, "name": "قسم الاختبار", "code": "TST",
        })
        assert len(list_departments()) == 1

        update_department(dept_id, {"name": "قسم محدث"})
        assert list_departments()[0].name == "قسم محدث"

    def test_employee_code_auto(self, app, db, tenant):
        from modules.hr.services.hr_service import create_employee, get_employee

        emp_id = create_employee({
            "tenant_id": tenant.id, "full_name": "موظف بلا رمز",
            "base_salary": "500000",
        })
        emp = get_employee(emp_id, tenant.id)
        assert emp.employee_code == "EMP-0001"
        assert emp.base_salary == 500_000

    def test_leave_flow(self, app, db, tenant):
        from modules.hr.services.hr_service import (
            create_leave, decide_leave, create_department,
        )
        from modules.hr.models.hr_models import LeaveRequest

        emp = _make_employee(db, tenant.id, idx=99)
        leave_id = create_leave({
            "tenant_id": tenant.id,
            "employee_id": emp.id,
            "leave_type": "annual",
            "start_date": "2026-03-01",
            "end_date": "2026-03-05",
        })

        leave = db.session.get(LeaveRequest, leave_id)
        assert leave.days == 5
        assert leave.status == "pending"

        # طلب متداخل يُرفض
        with pytest.raises(ValueError, match="متداخلة"):
            create_leave({
                "tenant_id": tenant.id,
                "employee_id": emp.id,
                "leave_type": "sick",
                "start_date": "2026-03-03",
                "end_date": "2026-03-10",
            })

        decide_leave(leave_id, "approved", decided_by=None)
        assert db.session.get(LeaveRequest, leave_id).status == "approved"

    def test_attendance_late_detection(self, app, db, tenant):
        from modules.hr.services.hr_service import upsert_attendance
        from modules.hr.models.hr_models import AttendanceRecord
        from datetime import date

        emp = _make_employee(db, tenant.id, idx=98)
        upsert_attendance({
            "tenant_id": tenant.id,
            "employee_id": emp.id,
            "date": "2026-03-01",
            "status": "present",
            "check_in": "09:40",
        })

        rec = AttendanceRecord.query.filter_by(
            employee_id=emp.id, date=date(2026, 3, 1)
        ).first()
        assert rec.status == "late"  # بعد 9:15

    def test_payroll_run_and_totals(self, app, db, tenant):
        from modules.hr.services.hr_service import create_payroll_run, get_payroll_run

        _make_employee(db, tenant.id, "موظف أ", 1_000_000, idx=1)
        _make_employee(db, tenant.id, "موظف ب", 2_000_000, idx=2)

        with app.test_request_context():
            from flask import session
            session["current_tenant_id"] = tenant.id
            run_id = create_payroll_run(2026, 3)

        run = get_payroll_run(run_id)

        assert run.status == "draft"
        assert len(run.items) == 2
        assert run.total_gross == 3_000_000
        assert run.total_net == 3_000_000

        # مسير مكرر لنفس الفترة يُرفض
        with pytest.raises(ValueError, match="مسبقاً"):
            with app.test_request_context():
                from flask import session
                session["current_tenant_id"] = tenant.id
                create_payroll_run(2026, 3)


# ============================================================
#   5) الربط بين الأقسام والمحاسبة
# ============================================================

class TestCrossModulePosting:

    def test_expense_creates_journal_entry(self, app, db, tenant):
        from modules.accounting.services.accounting_service import ensure_default_accounts
        from modules.expenses.services.services import create_expense
        from modules.accounting.models.accounting_models import JournalEntry

        ensure_default_accounts(tenant.id)

        with app.test_request_context():
            from flask import session
            session["current_tenant_id"] = tenant.id
            expense_id = create_expense({
                "amount": "250000",
                "category": "كهرباء",
                "date": "2026-03-01",
                "notes": "اختبار ربط",
            })

        entry = JournalEntry.query.filter_by(
            tenant_id=tenant.id, reference_type="expense",
            reference_id=expense_id, status="posted",
        ).first()

        assert entry is not None
        assert entry.is_balanced
        assert entry.total_debit == 250_000
        # مدين: مصاريف تشغيلية — دائن: الصندوق
        line_debit = [l for l in entry.lines if l.debit > 0][0]
        line_credit = [l for l in entry.lines if l.credit > 0][0]
        assert line_debit.account.code == "5102"
        assert line_credit.account.code == "1101"

    def test_payroll_approval_creates_journal_entry(self, app, db, tenant):
        from modules.accounting.services.accounting_service import ensure_default_accounts
        from modules.hr.services.hr_service import create_payroll_run, approve_payroll_run

        ensure_default_accounts(tenant.id)
        _make_employee(db, tenant.id, "موظف رواتب", 1_500_000, idx=7)

        with app.test_request_context():
            from flask import session
            session["current_tenant_id"] = tenant.id
            run_id = create_payroll_run(2026, 4)

        approve_payroll_run(run_id)

        from modules.hr.models.hr_models import PayrollRun
        from modules.accounting.models.accounting_models import JournalEntry

        run = db.session.get(PayrollRun, run_id)
        assert run.status == "approved"
        assert run.journal_entry_id is not None
        assert run.journal_entry.is_balanced

        # مدين: رواتب وأجور — دائن: رواتب مستحقة
        je = db.session.get(JournalEntry, run.journal_entry_id)
        line_debit = [l for l in je.lines if l.debit > 0][0]
        line_credit = [l for l in je.lines if l.credit > 0][0]
        assert line_debit.account.code == "5103"
        assert line_credit.account.code == "2102"

    def test_posting_is_idempotent(self, app, db, tenant):
        from modules.accounting.services.accounting_service import ensure_default_accounts
        from modules.accounting.services.posting_service import post_expense_journal
        from modules.expenses.models.expenses_model import Expense

        ensure_default_accounts(tenant.id)

        expense = Expense(
            tenant_id=tenant.id, amount=100_000,
            category="اختبار", date=__import__("datetime").datetime.utcnow(),
        )
        db.session.add(expense)
        db.session.commit()

        first = post_expense_journal(expense.id)
        second = post_expense_journal(expense.id)  # نفس المرجع — لا تكرار

        from modules.accounting.models.accounting_models import JournalEntry
        count = JournalEntry.query.filter_by(
            reference_type="expense", reference_id=expense.id
        ).count()

        assert first is not None
        assert second is None
        assert count == 1
