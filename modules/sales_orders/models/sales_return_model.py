from datetime import datetime
from extensions import db


# ============================================================
#   Sales Return — Header
# ============================================================

class SalesReturnHeader(db.Model):
    __tablename__ = "sales_return_headers"
    __table_args__ = (
        db.Index("idx_srh_so_id", "so_id"),
        db.Index("idx_srh_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    so_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_orders.id"),
        nullable=False
    )

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id"),
        nullable=False
    )

    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("warehouses.id"),
        nullable=False
    )

    status = db.Column(db.String(20), default="draft")  # draft / confirmed
    reason = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime, nullable=True)

    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    confirmed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    # --------------------------------------------------------
    #   Relationships
    # --------------------------------------------------------
    lines = db.relationship(
        "SalesReturnLine",
        backref="header",
        lazy=True,
        cascade="all, delete-orphan"
    )

    sales_order = db.relationship("SalesOrder", backref="return_headers")

    customer = db.relationship("Customer")
    warehouse = db.relationship("Warehouse")

    created_by = db.relationship("User", foreign_keys=[created_by_id])
    confirmed_by = db.relationship("User", foreign_keys=[confirmed_by_id])

    # --------------------------------------------------------
    #   Helpers
    # --------------------------------------------------------

    @property
    def is_draft(self):
        return (self.status or "").lower() == "draft"

    @property
    def is_confirmed(self):
        return (self.status or "").lower() == "confirmed"

    def __repr__(self):
        return f"<SalesReturnHeader #{self.id} - SO {self.so_id} - {self.status}>"


# ============================================================
#   Sales Return — Line
# ============================================================

class SalesReturnLine(db.Model):
    __tablename__ = "sales_return_lines"
    __table_args__ = (
        db.Index("idx_srl_header_id", "header_id"),
        db.Index("idx_srl_so_item_id", "so_item_id"),
    )

    id = db.Column(db.Integer, primary_key=True)

    header_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_return_headers.id"),
        nullable=False
    )

    so_item_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_order_items.id"),
        nullable=False
    )

    item_id = db.Column(
        db.Integer,
        db.ForeignKey("items.id"),
        nullable=False
    )

    returned_qty = db.Column(db.Float, nullable=False, default=0)
    unit_price = db.Column(db.Float, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    item = db.relationship("Item")
    so_item = db.relationship("SalesOrderItem")

    def __repr__(self):
        return f"<SalesReturnLine #{self.id} - Item {self.item_id}>"