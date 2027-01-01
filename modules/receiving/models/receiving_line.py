from datetime import datetime
from extensions import db
from sqlalchemy import event, select


class ReceivingLine(db.Model):
    __tablename__ = "receiving_lines"

    id = db.Column(db.Integer, primary_key=True)

    # --------------------------------------------------------
    #   SaaS — نطاق المستأجر (يخضع لفلتر العزل العام في app.py).
    #   يُشتق من مستند الاستلام (الرأس) تلقائياً عند الإدراج.
    # --------------------------------------------------------
    tenant_id = db.Column(db.Integer, index=True)

    # الربط مع مستند الاستلام (ReceivingHeader)
    header_id = db.Column(
        db.Integer,
        db.ForeignKey("receiving_headers.id", ondelete="CASCADE"),
        nullable=False
    )

    # الربط مع سطر أمر الشراء
    po_item_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_order_items.id"),
        nullable=False
    )

    # الربط مع الصنف
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)

    # --------------------------------------------------------
    #   Quantities — الكميات
    # --------------------------------------------------------

    # الكمية المستلمة في هذا المستند
    received_qty = db.Column(db.Float, nullable=False, default=0)

    # Quality breakdown
    accepted_qty = db.Column(db.Float, nullable=True)
    rejected_qty = db.Column(db.Float, nullable=True)
    damaged_qty = db.Column(db.Float, nullable=True)
    returned_qty = db.Column(db.Float, nullable=True)

    # UOM
    unit = db.Column(db.String(20), nullable=True)
    base_unit = db.Column(db.String(20), nullable=True)
    conversion_factor = db.Column(db.Float, nullable=True)
    base_received_qty = db.Column(db.Float, nullable=True)

    # --------------------------------------------------------
    #   Pricing / Costing
    # --------------------------------------------------------

    unit_price = db.Column(db.Float, nullable=False, default=0)

    # سعر الـ PO الأصلي (للفروقات)
    po_unit_price = db.Column(db.Float, nullable=True)

    variance_amount = db.Column(db.Float, nullable=True)
    variance_percent = db.Column(db.Float, nullable=True)

    landed_cost = db.Column(db.Float, nullable=True)
    allocated_cost = db.Column(db.Float, nullable=True)
    total_cost = db.Column(db.Float, nullable=True)

    # عملة السطر في الاستلام
    currency = db.Column(db.String(10), nullable=True)
    exchange_rate = db.Column(db.Float, nullable=True)

    # --------------------------------------------------------
    #   Metadata
    # --------------------------------------------------------

    note = db.Column(db.Text, nullable=True)

    received_at = db.Column(db.DateTime, nullable=True)
    inspected_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    # العلاقات
    item = db.relationship("Item")
    po_item = db.relationship("PurchaseOrderItem")
    header = db.relationship("ReceivingHeader", back_populates="lines")

    def __repr__(self):
        return f"<ReceivingLine #{self.id} item={self.item_id} qty={self.received_qty}>"


# ============================================================
#   اشتقاق المستأجر عند الإدراج — من رأس المستند أولاً ثم من الصنف.
#   السطور تُدرج مع الرأس بترتيب واحد (cascade) فرأس المستند يكون قد حصل
#   على مستأجره في الـ flush نفسه قبل سطوره.
# ============================================================
@event.listens_for(ReceivingLine, "before_insert")
def _derive_receiving_line_tenant(mapper, connection, target):
    if target.tenant_id is not None:
        return
    metadata = db.metadata
    for column_name, table_name in (
        ("header_id", "receiving_headers"),
        ("item_id", "items"),
    ):
        parent_id = getattr(target, column_name, None)
        if parent_id is None:
            continue
        parent = metadata.tables.get(table_name)
        if parent is None or "tenant_id" not in parent.c:
            continue
        tenant_id = connection.execute(
            select(parent.c.tenant_id).where(parent.c.id == parent_id)
        ).scalar()
        if tenant_id is not None:
            target.tenant_id = tenant_id
            return