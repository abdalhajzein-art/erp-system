from datetime import datetime
from extensions import db
from sqlalchemy import event, select


class ReceivingHeader(db.Model):
    __tablename__ = "receiving_headers"

    id = db.Column(db.Integer, primary_key=True)

    # --------------------------------------------------------
    #   SaaS — نطاق المستأجر (يخضع لفلتر العزل العام في app.py).
    #   يُشتق من أمر الشراء تلقائياً عند الإدراج (انظر الحدث أسفل النموذج).
    # --------------------------------------------------------
    tenant_id = db.Column(db.Integer, index=True)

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


# ============================================================
#   اشتقاق المستأجر عند الإدراج — يعمل في أي سياق (طلب / خلفية):
#   من أمر الشراء أولاً (po_id)، ثم المورد، ثم المستودع. خطاب before_flush
#   في app.py يملأ tenant_id داخل طلب المستأجر فقط؛ هذا الاشتقاق يضمن ألا
#   يبقى مستند استلام بلا مستأجر فيختفي عن شركته بفلتر العزل.
# ============================================================
@event.listens_for(ReceivingHeader, "before_insert")
def _derive_receiving_header_tenant(mapper, connection, target):
    if target.tenant_id is not None:
        return
    metadata = db.metadata
    for column_name, table_name in (
        ("po_id", "purchase_orders"),
        ("supplier_id", "suppliers"),
        ("warehouse_id", "warehouses"),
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