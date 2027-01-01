from extensions import db
from datetime import datetime


class Transaction(db.Model):
    """حركة مالية عامة (الجدول الأصلي). الحركات الفعلية في النظام تُسجَّل في
    FinancialTransaction (financial_transactions) وهي بخانة tenant_id منذ نشأتها؛
    هذا النموذج يبقى ليتوافق مع أي قاعدة قديمة تحمل الجدول، مع خانة المستأجر
    حتى يخضع لفلتر العزل العام مثل بقية الجداول ذات النطاق."""
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)

    # SaaS — نطاق المستأجر (يملؤه خطاف before_flush في app.py من سياق الطلب)
    tenant_id = db.Column(db.Integer, index=True)

    # قيمة الحركة (موجب = دخل، سالب = خرج)
    amount = db.Column(db.Float, nullable=False)

    # وصف الحركة
    description = db.Column(db.String(255), nullable=True)

    # نوع الحركة (financial / purchase / sale / expense / adjustment)
    type = db.Column(db.String(50), default="financial")

    # التواريخ الموحدة
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    def __repr__(self):
        return f"<Transaction {self.id} - {self.amount}>"