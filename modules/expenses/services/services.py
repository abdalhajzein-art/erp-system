from datetime import datetime
from extensions import db
from modules.expenses.models.expenses_model import Expense
from sqlalchemy import func

# ⭐ الاستيراد الصحيح
from modules.transactions.services.financial_transactions_service import add_transaction


# ============================================================
#   دالة موحدة لتصحيح supplier_id
# ============================================================

def normalize_supplier_id(value):
    """
    تحويل supplier_id إلى None أو int بشكل آمن
    لأن الاختبار يرسل أحياناً:
    null / "null" / "" / "None"
    """
    if value in (None, "", "null", "None"):
        return None
    try:
        return int(value)
    except Exception:
        return None


# ============================================================
#   قائمة المصاريف
# ============================================================

def list_expenses():
    return Expense.query.order_by(Expense.id.desc()).all()


def get_expense(expense_id):
    return Expense.query.get_or_404(expense_id)


# ============================================================
#   إنشاء مصروف
# ============================================================

def create_expense(data):

    date_str = data.get("date")
    date = (
        datetime.strptime(date_str, "%Y-%m-%d")
        if date_str else datetime.utcnow()
    )

    # 🔒 أمن: tenant_id من الجلسة فقط — لا يُؤتمن من الحمولة أبداً
    # (كان: data.get("tenant_id") or current_tenant_id() — ثغرة حقن عبر المستأجرين)
    from modules.tenants.utils import current_tenant_id
    tenant_id = current_tenant_id()

    expense = Expense(
        tenant_id=tenant_id,
        amount=float(data.get("amount") or 0),
        category=data.get("category"),
        supplier_id=normalize_supplier_id(data.get("supplier_id")),
        notes=data.get("notes"),
        date=date,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.session.add(expense)
    db.session.commit()

    # ⭐ تسجيل العملية المالية (قيمة سالبة)
    add_transaction(
        operation_type="مصروف",
        amount=-expense.amount,
        reference_type="مصروف",
        reference_id=expense.id,
        note=expense.notes or f"مصروف رقم {expense.id}"
    )

    # 🔗 الربط المحاسبي — قيد تلقائي (مصاريف تشغيلية / الصندوق أو الموردون)
    # محمي بـ try/except حتى لا يتعطل تسجيل المصروف مهما حدث في المحاسبة
    try:
        from modules.accounting.services.posting_service import post_expense_journal
        post_expense_journal(expense.id)
    except Exception as e:
        print(f"⚠ تعذر ترحيل قيد المصروف رقم {expense.id}: {e}")

    return expense.id


# ============================================================
#   تعديل مصروف (مصحّحة بالكامل)
# ============================================================

def update_expense(expense_id, data):
    expense = Expense.query.get_or_404(expense_id)

    # التاريخ
    date_str = data.get("date")
    date = (
        datetime.strptime(date_str, "%Y-%m-%d")
        if date_str else expense.date
    )

    # ⭐ أهم جزء — استخدام القيمة القديمة إذا لم تُرسل قيمة جديدة
    expense.amount = float(data.get("amount") or expense.amount)
    expense.category = data.get("category") or expense.category
    expense.supplier_id = (
        normalize_supplier_id(data.get("supplier_id"))
        if data.get("supplier_id") is not None
        else expense.supplier_id
    )
    expense.notes = (
        data.get("notes")
        if data.get("notes") is not None
        else expense.notes
    )
    expense.date = date
    expense.updated_at = datetime.utcnow()

    db.session.commit()
    return True


# ============================================================
#   حذف مصروف
# ============================================================

def delete_expense(expense_id):
    expense = Expense.query.get_or_404(expense_id)
    db.session.delete(expense)
    db.session.commit()
    return True


# ============================================================
#   تقرير المصاريف (فلترة + مجموع)
# ============================================================

def list_expenses_report(start_date=None, end_date=None, category=None, supplier_id=None):

    filters = []

    if start_date:
        filters.append(Expense.date >= start_date)

    if end_date:
        filters.append(Expense.date <= end_date)

    if category:
        filters.append(Expense.category == category)

    if supplier_id:
        filters.append(Expense.supplier_id == supplier_id)

    from sqlalchemy.orm import joinedload

    # المرحلة 6: تحميل المورد مسبقًا بدل استعلام لكل مصروف (N+1)
    expenses = (
        Expense.query
        .options(joinedload(Expense.supplier))
        .filter(*filters)
        .order_by(Expense.date.desc(), Expense.id.desc())
        .all()
    )

    total = (
        db.session.query(func.coalesce(func.sum(Expense.amount), 0))
        .filter(*filters)
        .scalar()
    )

    return expenses, total


# ============================================================
#   تجميع المصاريف حسب التصنيف
# ============================================================

def expenses_group_by_category(start_date=None, end_date=None):

    filters = []

    if start_date:
        filters.append(Expense.date >= start_date)

    if end_date:
        filters.append(Expense.date <= end_date)

    results = (
        db.session.query(
            Expense.category,
            func.sum(Expense.amount).label("total")
        )
        .filter(*filters)
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount).desc())
        .all()
    )

    return results