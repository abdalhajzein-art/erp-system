from datetime import datetime
from extensions import db


class ReceivingHeader(db.Model):
    __tablename__ = "receiving_headers"

    id = db.Column(db.Integer, primary_key=True)

    # رقم مستند الاستلام (GRN)
    grn_number = db.Column(db.String(50), nullable=True, unique=False)
    revision_number = db.Column(db.Integer, default=0, nullable=False)

    # الربط مع أمر الشراء
    po_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=False)

    # معلومات المورد والمستودع
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)

    # --------------------------------------------------------
    #   الحالة + Workflow
    # --------------------------------------------------------

    status = db.Column(db.String(20), default="draft", nullable=False)
    # inspection_status: pending / accepted / rejected
    inspection_status = db.Column(db.String(20), nullable=True)
    # quality_status: good / damaged / returned
    quality_status = db.Column(db.String(20), nullable=True)

    submitted_at = db.Column(db.DateTime, nullable=True)
    submitted_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    approved_at = db.Column(db.DateTime, nullable=True)
    approved_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    rejected_at = db.Column(db.DateTime, nullable=True)
    rejected_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)

    closed_at = db.Column(db.DateTime, nullable=True)
    closed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    # وقت الاستلام الفعلي
    received_at = db.Column(db.DateTime, nullable=True)
    received_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    # --------------------------------------------------------
    #   المالية / الأداء
    # --------------------------------------------------------

    total_received_qty_cache = db.Column(db.Float, nullable=True)
    total_received_value = db.Column(db.Float, nullable=True)
    variance_total = db.Column(db.Float, nullable=True)

    # lead time / delay
    lead_time_days = db.Column(db.Float, nullable=True)
    delay_days = db.Column(db.Float, nullable=True)

    # ملاحظات
    notes = db.Column(db.Text, nullable=True)
    inspection_notes = db.Column(db.Text, nullable=True)

    # الطوابع الزمنية
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    updated_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    # العلاقات
    supplier = db.relationship("Supplier")
    warehouse = db.relationship("Warehouse")

    lines = db.relationship(
        "ReceivingLine",
        back_populates="header",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<ReceivingHeader #{self.id} PO={self.po_id} status={self.status}>"

    # --------------------------------------------------------
    #   Helpers — Status
    # --------------------------------------------------------

    @property
    def status_normalized(self):
        return (self.status or "").lower()

    @property
    def is_draft(self):
        return self.status_normalized == "draft"

    @property
    def is_confirmed(self):
        return self.status_normalized == "confirmed"

    @property
    def is_void(self):
        return self.status_normalized == "void"

    # --------------------------------------------------------
    #   Helpers — Totals
    # --------------------------------------------------------

    def total_received_qty(self):
        if self.lines:
            return sum(float(ln.received_qty or 0) for ln in self.lines)
        return 0.0

    def total_items(self):
        return len(self.lines or [])