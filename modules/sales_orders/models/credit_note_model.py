from datetime import datetime
from extensions import db


# ============================================================
#   Credit Note — Header
# ============================================================

class CreditNoteHeader(db.Model):
    __tablename__ = "credit_note_headers"
    __table_args__ = (
        db.Index("idx_cnh_so_id", "so_id"),
        db.Index("idx_cnh_return_id", "return_id"),
        db.Index("idx_cnh_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    # الربط الأساسي
    so_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_orders.id"),
        nullable=False
    )

    # الربط الاختياري مع المرتجع
    return_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_return_headers.id"),
        nullable=True
    )

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id"),
        nullable=False
    )

    status = db.Column(db.String(20), default="draft")  # draft / confirmed
    reason = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    total_amount = db.Column(db.Float, default=0.0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime, nullable=True)

    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    confirmed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    # --------------------------------------------------------
    #   Relationships
    # --------------------------------------------------------
    lines = db.relationship(
        "CreditNoteLine",
        backref="header",
        lazy=True,
        cascade="all, delete-orphan"
    )

    sales_order = db.relationship("SalesOrder", backref="credit_notes")
    sales_return = db.relationship("SalesReturnHeader", backref="credit_notes")

    customer = db.relationship("Customer")
    created_by = db.relationship("User", foreign_keys=[created_by_id])
    confirmed_by = db.relationship("User", foreign_keys=[confirmed_by_id])

    @property
    def is_draft(self):
        return (self.status or "").lower() == "draft"

    @property
    def is_confirmed(self):
        return (self.status or "").lower() == "confirmed"

    def __repr__(self):
        return f"<CreditNote #{self.id} - SO {self.so_id} - {self.status}>"


# ============================================================
#   Credit Note — Line
# ============================================================

class CreditNoteLine(db.Model):
    __tablename__ = "credit_note_lines"
    __table_args__ = (
        db.Index("idx_cnl_header_id", "header_id"),
        db.Index("idx_cnl_so_item_id", "so_item_id"),
        db.Index("idx_cnl_return_line_id", "return_line_id"),
    )

    id = db.Column(db.Integer, primary_key=True)

    header_id = db.Column(
        db.Integer,
        db.ForeignKey("credit_note_headers.id"),
        nullable=False
    )

    # الربط الأساسي مع سطر SO
    so_item_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_order_items.id"),
        nullable=False
    )

    # الربط الاختياري مع سطر المرتجع
    return_line_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_return_lines.id"),
        nullable=True
    )

    item_id = db.Column(
        db.Integer,
        db.ForeignKey("items.id"),
        nullable=False
    )

    qty = db.Column(db.Float, nullable=False, default=0)
    unit_price = db.Column(db.Float, nullable=False, default=0)
    total = db.Column(db.Float, nullable=False, default=0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    item = db.relationship("Item")
    so_item = db.relationship("SalesOrderItem")
    return_line = db.relationship("SalesReturnLine")

    def __repr__(self):
        return f"<CreditNoteLine #{self.id} - Item {self.item_id}>"