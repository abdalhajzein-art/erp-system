from extensions import db
from datetime import datetime

# === Import الصحيح بعد نقل الموديلات ===
from modules.transactions.models.financial_transaction_model import FinancialTransaction


def add_transaction(operation_type, amount, reference_type=None, reference_id=None, note=None):
    """
    تسجيل عملية مالية في دفتر القيود
    """

    transaction = FinancialTransaction(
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