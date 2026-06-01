from extensions import db
from datetime import datetime


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)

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