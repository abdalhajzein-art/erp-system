from datetime import datetime
from extensions import db


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(100), nullable=False)

    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=True)

    notes = db.Column(db.Text)
    date = db.Column(db.DateTime, default=datetime.utcnow)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # العلاقة مع المورد
    supplier = db.relationship("Supplier")

    def __repr__(self):
        return f"<Expense #{self.id} - {self.amount}>"