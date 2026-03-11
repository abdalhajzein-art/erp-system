from datetime import datetime
from extensions import db


class Supplier(db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(200), nullable=False)
    company = db.Column(db.String(200))
    phone = db.Column(db.String(100))
    email = db.Column(db.String(200))
    address = db.Column(db.String(300))
    tax_number = db.Column(db.String(100))
    notes = db.Column(db.String(500))

    tenant_id = db.Column(db.Integer, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # ============================================================
    #   العلاقات
    # ============================================================

    # علاقة مع المصاريف (back_populates من الجهتين)
    expenses = db.relationship(
        "Expense",
        back_populates="supplier",
        lazy=True,
        foreign_keys="Expense.supplier_id"
    )

    # علاقة مع حركة المخزون
    stock_movements = db.relationship(
        "StockMovement",
        backref="supplier_stock",
        lazy=True,
        foreign_keys="StockMovement.supplier_id"
    )

    # علاقة مع أوامر الشراء (موجودة داخل PurchaseOrder)
    # Supplier سيملك supplier.purchase_orders تلقائياً
    # لأن PurchaseOrder لديه:
    # supplier = db.relationship("Supplier", backref="purchase_orders")

    def __repr__(self):
        return f"<Supplier {self.id} - {self.name}>"