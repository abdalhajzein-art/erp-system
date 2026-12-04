# -*- coding: utf-8 -*-
"""
خدمة الترحيل التلقائي — الربط بين أقسام النظام والمحاسبة

كل قسم عند حدثه المالي (اعتماد/استلام/إنشاء) يولّد قيداً محاسبياً متوازناً:
  - المصاريف        → مصاريف تشغيلية (مدين) / الصندوق أو الموردون (دائن)
  - أوامر البيع     → العملاء (مدين) / إيرادات المبيعات (دائن)
  - استلام الشراء   → المخزون (مدين) / الموردون (دائن)
  - مسير الرواتب    → رواتب وأجور (مدين) / رواتب مستحقة (دائن)

كل الدوال Idempotent: إذا وُجد قيد مرحّل لنفس المرجع لا يُنشأ قيد جديد.
كل استدعاء من الأقسام الأخرى محمي بـ try/except في مصدر الاستدعاء
حتى لا يتعطل عمل القسم الأصلي مهما حدث في المحاسبة.
"""
from datetime import datetime
from extensions import db

from modules.accounting.models.accounting_models import Account, JournalEntry
from modules.accounting.services.accounting_service import (
    ensure_default_accounts,
    create_journal_entry,
)


# ============================================================
#   أدوات مساعدة
# ============================================================

def _get_account(tenant_id, code):
    """إيجاد حساب برمز محدد (مع إنشاء الدليل الافتراضي عند الحاجة)"""
    acc = Account.query.filter_by(tenant_id=tenant_id, code=code).first()
    if not acc:
        # ربما شركة جديدة بلا دليل حسابات — أنشئه ثم أعد المحاولة
        ensure_default_accounts(tenant_id)
        acc = Account.query.filter_by(tenant_id=tenant_id, code=code).first()
    return acc


def _existing_reference(tenant_id, reference_type, reference_id):
    """هل يوجد قيد مرحّل لهذا المرجع مسبقاً؟ (منع التكرار)"""
    return (
        JournalEntry.query.filter_by(
            tenant_id=tenant_id,
            reference_type=reference_type,
            reference_id=reference_id,
            status="posted",
        ).first()
    )


def _post_simple(tenant_id, reference_type, reference_id, description,
                 debit_code, credit_code, amount, entry_date=None, created_by=None):
    """إنشاء قيد مزدوج بسيط (سطر مدين + سطر دائن)"""
    if not tenant_id or not amount or float(amount) == 0:
        return None

    if _existing_reference(tenant_id, reference_type, reference_id):
        return None  # قيد موجود مسبقاً — لا تكرار

    debit_acc = _get_account(tenant_id, debit_code)
    credit_acc = _get_account(tenant_id, credit_code)
    if not debit_acc or not credit_acc:
        return None  # دليل الحسابات غير جاهز — تخطي بصمت

    amount = round(float(amount), 2)

    return create_journal_entry(
        data={
            "tenant_id": tenant_id,
            "entry_date": (entry_date or datetime.utcnow()).strftime("%Y-%m-%d") if isinstance(entry_date, datetime) else entry_date,
            "description": description,
            "reference_type": reference_type,
            "reference_id": reference_id,
            "created_by": created_by,
        },
        lines=[
            {"account_id": debit_acc.id, "debit": amount, "credit": 0,
             "description": description},
            {"account_id": credit_acc.id, "debit": 0, "credit": amount,
             "description": description},
        ],
        auto_post=True,
    )


# ============================================================
#   1) المصاريف → قيد محاسبي
# ============================================================

def post_expense_journal(expense_id):
    """
    مصروف مسجَّل:
      مدين: مصاريف تشغيلية (5102)
      دائن: الصندوق (1101) أو الموردون (2101) إذا ارتبط بمورد
    """
    from modules.expenses.models.expenses_model import Expense

    expense = db.session.get(Expense, expense_id)
    if not expense or not expense.tenant_id:
        return None

    credit_code = "2101" if expense.supplier_id else "1101"
    credit_label = "الموردون" if expense.supplier_id else "الصندوق"

    return _post_simple(
        tenant_id=expense.tenant_id,
        reference_type="expense",
        reference_id=expense.id,
        description=f"مصروف رقم {expense.id} — {expense.category or 'بدون تصنيف'} (دفع عبر {credit_label})",
        debit_code="5102",
        credit_code=credit_code,
        amount=expense.amount,
        entry_date=expense.date,
    )


# ============================================================
#   2) أوامر البيع → قيد إيراد
# ============================================================

def post_sales_order_journal(order_id):
    """
    أمر بيع معتمد (اعتراف بالإيراد):
      مدين: العملاء (1103)
      دائن: إيرادات المبيعات (4101)
    """
    from modules.sales_orders.models.sales_orders_model import SalesOrder

    order = db.session.get(SalesOrder, order_id)
    if not order or not order.tenant_id:
        return None

    amount = float(getattr(order, "total_amount", 0) or 0)
    if amount <= 0:
        return None

    return _post_simple(
        tenant_id=order.tenant_id,
        reference_type="sales_order",
        reference_id=order.id,
        description=f"إيراد أمر بيع رقم {order.id}",
        debit_code="1103",
        credit_code="4101",
        amount=amount,
        entry_date=getattr(order, "created_at", None) or datetime.utcnow(),
    )


# ============================================================
#   3) استلام أوامر الشراء → قيد مخزون
# ============================================================

def post_purchase_receiving_journal(order_id):
    """
    بضاعة مستلمة من أمر شراء:
      مدين: المخزون (1104)
      دائن: الموردون (2101)
    """
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

    order = db.session.get(PurchaseOrder, order_id)
    if not order or not order.tenant_id:
        return None

    amount = float(
        getattr(order, "grand_total", 0)
        or getattr(order, "total_amount", 0)
        or 0
    )
    if amount <= 0:
        return None

    return _post_simple(
        tenant_id=order.tenant_id,
        reference_type="purchase_receiving",
        reference_id=order.id,
        description=f"استلام بضاعة أمر شراء رقم {order.id}",
        debit_code="1104",
        credit_code="2101",
        amount=amount,
        entry_date=datetime.utcnow(),
    )


# ============================================================
#   4) مسير الرواتب → قيد رواتب
# ============================================================

def post_payroll_journal(payroll_run_id):
    """
    مسير رواتب معتمد:
      مدين: رواتب وأجور (5103)
      دائن: رواتب مستحقة (2102)
    """
    from modules.hr.models.hr_models import PayrollRun

    run = db.session.get(PayrollRun, payroll_run_id)
    if not run or not run.tenant_id:
        return None

    if run.total_net and float(run.total_net) <= 0:
        return None

    return _post_simple(
        tenant_id=run.tenant_id,
        reference_type="payroll",
        reference_id=run.id,
        description=f"مسير رواتب {run.period_month}/{run.period_year}",
        debit_code="5103",
        credit_code="2102",
        amount=run.total_net,
        entry_date=datetime.utcnow(),
        created_by=run.created_by,
    )
