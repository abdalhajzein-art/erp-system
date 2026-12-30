from datetime import datetime
from extensions import db


class PosSale(db.Model):
    """عملية بيع سريعة من نقطة البيع (POS) — مرتبطة بالمستأجر"""
    __tablename__ = "pos_sales"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    receipt_no = db.Column(db.String(40), nullable=False, index=True)
    warehouse_id = db.Column(db.Integer, nullable=True)
    cashier_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    payment_method = db.Column(db.String(20), default="cash")  # cash | card | transfer
    subtotal = db.Column(db.Float, default=0.0)
    discount = db.Column(db.Float, default=0.0)
    total = db.Column(db.Float, default=0.0)
    paid = db.Column(db.Float, default=0.0)
    change_due = db.Column(db.Float, default=0.0)

    items_json = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    # ============================================================
    #   سلسلة السلامة المالية (Fiscal Integrity Chain)
    #   بصمة SHA-256 مربوطة بالفاتورة السابقة — تكشف تعديل المبالغ أو حذف فاتورة.
    #   الأعمدة nullable لتبقى الفواتير القديمة صالحة (تُبلَّغ كـ "غير مختومة").
    # ============================================================
    invoice_uuid = db.Column(db.String(36), nullable=True, index=True)
    prev_hash = db.Column(db.String(64), nullable=True)
    doc_hash = db.Column(db.String(64), nullable=True, index=True)
