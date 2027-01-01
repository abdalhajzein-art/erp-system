# -*- coding: utf-8 -*-
"""
خدمة الترحيل التلقائي — الربط بين أقسام النظام والمحاسبة

كل قسم عند حدثه المالي (اعتماد/استلام/إنشاء) يولّد قيداً محاسبياً متوازناً:
  - المصاريف        → مصاريف تشغيلية (مدين) / الصندوق أو الموردون (دائن)
  - أوامر البيع     → العملاء (مدين) / إيرادات المبيعات (دائن)
  - مستندات الاستلام → المخزون (مدين) / الموردون (دائن) — قيد لكل مستند بقيمته
  - مرتجع البيع     → إيرادات المبيعات (مدين) / العملاء (دائن)
  - مرتجع الشراء    → الموردون (مدين) / المخزون (دائن) — بالتكلفة
  - التلف/الانتهاء  → خسائر التلف والانتهاء (مدين) / المخزون (دائن) — بالتكلفة
  - مسير الرواتب    → رواتب وأجور (مدين) / رواتب مستحقة (دائن)

كل الدوال Idempotent: إذا وُجد قيد مرحّل لنفس المرجع لا يُنشأ قيد جديد.
كل استدعاء من الأقسام الأخرى محمي بـ try/except في مصدر الاستدعاء
حتى لا يتعطل عمل القسم الأصلي مهما حدث في المحاسبة.

العزل: كل دالة تشتق المستأجر من مستندها (لا من العميل)، وحارس القيود على مستوى
الجلسة (entry_guard.py) يرفض أي قيد بحساب يخص شركة أخرى — فيشمل كل مسار إنشاء.
"""
from datetime import datetime
from extensions import db

from modules.accounting.models.accounting_models import Account, JournalEntry
from modules.accounting.services.accounting_service import (
    ensure_default_accounts,
    ensure_standard_accounts,
    create_journal_entry,
)


# ============================================================
#   أدوات مساعدة
# ============================================================

def _get_account(tenant_id, code):
    """إيجاد حساب برمز محدد (مع إنشاء الدليل الافتراضي عند الحاجة)

    الشركة القائمة التي تأسست قبل إضافة حساب قياسي (مثل 5104) يُضاف لها الحساب
    الناقص من الدليل القياسي — idempotent ولا يمسّ حسابًا قائمًا.
    """
    acc = Account.query.filter_by(tenant_id=tenant_id, code=code).first()
    if not acc:
        # ربما شركة جديدة بلا دليل حسابات — أنشئه ثم أعد المحاولة
        ensure_default_accounts(tenant_id)
        acc = Account.query.filter_by(tenant_id=tenant_id, code=code).first()
    if not acc:
        # دليل قائم أُنشئ قبل هذا الحساب القياسي — أضفه وحده
        ensure_standard_accounts(tenant_id, codes=[code])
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
    بضاعة مستلمة من أمر شراء — قيد لكل مستند استلام مؤكد تابع للأمر
    (مدين: المخزون / دائن: الموردون) بقيمة المستند الفعلية.

    قبل المرحلة 4 كان يرحّل كامل قيمة أمر الشراء عند أول استلام (حتى لو جزئيًا)
    بمرجع واحد فيمنع قيد أي استلام لاحق. الآن يفوّض إلى post_receiving_journal
    لكل مستند، وكل قيد معزول بمرجع مستنده.
    """
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

    order = db.session.get(PurchaseOrder, order_id)
    if not order or not order.tenant_id:
        return None

    entry_id = None
    for header in order.receiving_headers:
        if (header.status or "").lower() != "confirmed":
            continue
        entry_id = post_receiving_journal(header.id) or entry_id
    return entry_id


# ============================================================
#   3ب) مستند الاستلام (GRN) → قيد مخزون معزول بالمستند
# ============================================================

def post_receiving_journal(receiving_header_id):
    """
    مستند استلام مؤكد:
      مدين: المخزون (1104)
      دائن: الموردون (2101)
    المبلغ = Σ (الكمية المستلمة × سعر الاستلام) — لا قيمة أمر الشراء كاملة.
    """
    from modules.receiving.models.receiving_header import ReceivingHeader

    header = db.session.get(ReceivingHeader, receiving_header_id)
    if not header or not header.tenant_id:
        return None
    if (header.status or "").lower() != "confirmed":
        return None

    from modules.purchase_orders.models.purchase_order_model import PurchaseOrderItem
    po_prices = {
        row.id: float(row.unit_price or 0)
        for row in PurchaseOrderItem.query.filter_by(purchase_order_id=header.po_id).all()
    }
    amount = 0.0
    for line in header.lines:
        unit_price = float(line.unit_price or 0) or po_prices.get(line.po_item_id, 0.0)
        amount += float(line.received_qty or 0) * unit_price

    return _post_simple(
        tenant_id=header.tenant_id,
        reference_type="receiving",
        reference_id=header.id,
        description=f"استلام مستند رقم {header.grn_number or header.id} (أمر شراء {header.po_id})",
        debit_code="1104",
        credit_code="2101",
        amount=round(amount, 2),
        entry_date=header.received_at or datetime.utcnow(),
    )


# ============================================================
#   3ج) مرتجع الشراء → قيد معزول بالمرتجع
# ============================================================

def post_purchase_return_journal(return_id):
    """
    مرتجع شراء مؤكد — البضاعة تعود للمورد بالتكلفة:
      مدين: الموردون (2101)
      دائن: المخزون (1104)
    المبلغ = تكلفة البضاعة المرتجعة من حركة الصرف المرتبطة (المتوسط المتحرك).
    """
    from modules.purchase_orders.models.purchase_return_model import PurchaseReturnHeader
    from modules.inventory.models.stock_movement_model import StockMovement

    header = db.session.get(PurchaseReturnHeader, return_id)
    if not header or not header.tenant_id:
        return None

    cost = db.session.query(
        db.func.coalesce(db.func.sum(StockMovement.total_cost), 0)
    ).filter(
        StockMovement.tenant_id == header.tenant_id,
        StockMovement.reference_type == "purchase_return",
        StockMovement.reference_id == header.id,
        StockMovement.movement_type == "OUT",
    ).scalar()

    amount = float(cost or 0)
    if amount <= 0:
        # حركة بلا تكلفة مرصّدة: قيمة سطور المرتجع بالسعر
        amount = sum(float(ln.returned_qty or 0) * float(ln.unit_price or 0) for ln in header.lines)

    return _post_simple(
        tenant_id=header.tenant_id,
        reference_type="purchase_return",
        reference_id=header.id,
        description=f"مرتجع شراء رقم {header.id} (أمر شراء {header.po_id})",
        debit_code="2101",
        credit_code="1104",
        amount=amount,
        entry_date=header.confirmed_at or datetime.utcnow(),
    )


# ============================================================
#   3د) مرتجع البيع → قيد معزول بالمرتجع
# ============================================================

def post_sales_return_journal(return_id):
    """
    مرتجع بيع مؤكد — إيراد البيع يُسترد والذمة تُخفَّض:
      مدين: إيرادات المبيعات (4101)
      دائن: العملاء (1103)
    المبلغ = Σ (الكمية المرتجعة × سعر البيع) لسطور المرتجع.
    """
    from modules.sales_orders.models.sales_return_model import SalesReturnHeader, SalesReturnLine
    from modules.sales_orders.models.sales_orders_model import SalesOrderItem

    header = db.session.get(SalesReturnHeader, return_id)
    if not header or not header.tenant_id:
        return None

    prices = {
        row.id: float(row.unit_price or 0)
        for row in SalesOrderItem.query.filter(SalesOrderItem.id.in_([ln.so_item_id for ln in header.lines])).all()
    } if header.lines else {}

    amount = sum(
        float(ln.returned_qty or 0) * (float(ln.unit_price or 0) or prices.get(ln.so_item_id, 0.0))
        for ln in header.lines
    )

    return _post_simple(
        tenant_id=header.tenant_id,
        reference_type="sales_return",
        reference_id=header.id,
        description=f"مرتجع بيع رقم {header.id} (أمر بيع {header.so_id})",
        debit_code="4101",
        credit_code="1103",
        amount=amount,
        entry_date=header.confirmed_at or datetime.utcnow(),
    )


# ============================================================
#   3هـ) خسارة التلف / انتهاء الصلاحية → قيد معزول بالمستند
# ============================================================

def post_damage_loss_journal(expiry_damage_id):
    """
    مستند تلف أو انتهاء صلاحية مرحّل — البضاعة التالفة تُخرج بالمخزون وتُحمَّل خسارة:
      مدين: خسائر التلف والانتهاء (5104)
      دائن: المخزون (1104)
    المبلغ = تكلفة الكمية التالفة من حركة الصرف المرتبطة (المتوسط المتحرك).
    """
    from modules.expiry_damage.models.expiry_damage_model import ExpiryDamage
    from modules.inventory.models.stock_movement_model import StockMovement

    obj = db.session.get(ExpiryDamage, expiry_damage_id)
    if not obj or not obj.tenant_id:
        return None
    if (obj.status or "").upper() != "POSTED":
        return None

    cost = db.session.query(
        db.func.coalesce(db.func.sum(StockMovement.total_cost), 0)
    ).filter(
        StockMovement.tenant_id == obj.tenant_id,
        StockMovement.reference_type == "EXPIRY_DAMAGE",
        StockMovement.reference_id == obj.id,
        StockMovement.movement_type == "OUT",
    ).scalar()

    reason_label = "انتهاء صلاحية" if (obj.reason or "").upper() == "EXPIRY" else "تلف"
    return _post_simple(
        tenant_id=obj.tenant_id,
        reference_type="expiry_damage",
        reference_id=obj.id,
        description=f"خسارة {reason_label} — مستند رقم {obj.id} ({obj.qty} وحدة)",
        debit_code="5104",
        credit_code="1104",
        amount=float(cost or 0),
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
