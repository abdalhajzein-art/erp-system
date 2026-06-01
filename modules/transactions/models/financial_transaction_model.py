from extensions import db
from datetime import datetime

class FinancialTransaction(db.Model):
    __tablename__ = "financial_transactions"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 لازم يكون داخل الكلاس
    tenant_id = db.Column(db.Integer, nullable=False)

    # نوع العملية: "بيع" / "شراء" / "مصروف" / "مخزون" / "إرجاع"
    operation_type = db.Column(db.String(50), nullable=False)

    # القيمة: موجبة أو سالبة
    amount = db.Column(db.Float, nullable=False)

    # نوع المرجع: "أمر بيع" / "أمر شراء" / "مصروف" ...
    reference_type = db.Column(db.String(50), nullable=True)

    # رقم المرجع: id من جدول آخر (مثل sales_orders.id)
    reference_id = db.Column(db.Integer, nullable=True)

    # ملاحظة مختصرة
    note = db.Column(db.String(255), nullable=True)

    # التاريخ
    created_at = db.Column(db.DateTime, default=datetime.utcnow)