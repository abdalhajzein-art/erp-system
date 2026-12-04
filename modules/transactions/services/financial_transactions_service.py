from extensions import db
from datetime import datetime

# === Import الصحيح بعد نقل الموديلات ===
from modules.transactions.models.financial_transaction_model import FinancialTransaction


def add_transaction(operation_type, amount, reference_type=None, reference_id=None, note=None, tenant_id=None):
    """
    تسجيل عملية مالية في دفتر القيود
    🔧 إصلاح: تعيين tenant_id (كان مفقوداً ويفشل الحفظ بسبب قيد NOT NULL)
    """

    if tenant_id is None:
        # من الجلسة إذا كنا داخل طلب HTTP
        try:
            from modules.tenants.utils import current_tenant_id
            tenant_id = current_tenant_id()
        except Exception:
            tenant_id = None

    transaction = FinancialTransaction(
        tenant_id=tenant_id,           # 🔥 الشركة صاحبة الحركة
        operation_type=operation_type,   # بيع / شراء / مصروف / مخزون / إرجاع
        amount=amount,                   # القيمة (موجب أو سالب)
        reference_type=reference_type,   # نوع المرجع (أمر بيع، أمر شراء...)
        reference_id=reference_id,       # رقم المرجع
        note=note,                       # ملاحظة مختصرة
        created_at=datetime.utcnow()
    )

    db.session.add(transaction)
    db.session.commit()

    return transaction
