from datetime import datetime
from extensions import db


# ============================================================
#   Purchase Return — Header
# ============================================================

class PurchaseReturnHeader(db.Model):
    __tablename__ = "purchase_return_headers"
    __table_args__ = (
        db.Index("idx_prh_po_id", "po_id"),
        db.Index("idx_prh_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    po_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_orders.id"),
        nullable=False
    )

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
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
        "PurchaseReturnLine",
        backref="header",
        lazy=True,
        cascade="all, delete-orphan"
    )

    purchase_order = db.relationship("PurchaseOrder", backref="return_headers")

    supplier = db.relationship("Supplier")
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
        return f"<PurchaseReturnHeader #{self.id} - PO {self.po_id} - {self.status}>"


# ============================================================
#   Purchase Return — Line
# ============================================================

class PurchaseReturnLine(db.Model):
    __tablename__ = "purchase_return_lines"
    __table_args__ = (
        db.Index("idx_prl_header_id", "header_id"),
        db.Index("idx_prl_po_item_id", "po_item_id"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    header_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_return_headers.id"),
        nullable=False
    )

    po_item_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_order_items.id"),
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
    po_item = db.relationship("PurchaseOrderItem")

    def __repr__(self):
        return f"<PurchaseReturnLine #{self.id} - Item {self.item_id}>"