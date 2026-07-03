from datetime import datetime
from extensions import db

# ============================================================
#   العملات المسموحة
# ============================================================

ALLOWED_CURRENCIES = ["SYP", "USD"]


# ============================================================
#   نموذج أمر الشراء
# ============================================================

class PurchaseOrder(db.Model):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        db.Index("idx_po_status", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    po_number = db.Column(db.String(50), unique=True, nullable=False)
    po_type = db.Column(db.String(20), default="STANDARD", nullable=False)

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

    # --------------------------------------------------------
    #   الحالة + الـ Workflow
    # --------------------------------------------------------

    status = db.Column(db.String(50), default="draft")
    status_sub = db.Column(db.String(50), nullable=True)

    approval_status = db.Column(db.String(20), nullable=True)
    required_approval_level = db.Column(db.Integer, nullable=True)
    approval_level = db.Column(db.Integer, nullable=True)

    submitted_at = db.Column(db.DateTime, nullable=True)
    submitted_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    approved_at = db.Column(db.DateTime, nullable=True)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    rejected_at = db.Column(db.DateTime, nullable=True)
    rejected_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)

    revision_number = db.Column(db.Integer, default=0, nullable=False)

    closed_at = db.Column(db.DateTime, nullable=True)
    closed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    reopened_at = db.Column(db.DateTime, nullable=True)
    reopened_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    close_reason = db.Column(db.String(255), nullable=True)

    # --------------------------------------------------------
    #   NEW — المستخدم المطلوب لاعتماد الطلب
    # --------------------------------------------------------

    approval_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    approval_user = db.relationship("User", foreign_keys=[approval_user_id])

    # --------------------------------------------------------
    #   التواريخ الأساسية
    # --------------------------------------------------------

    order_date = db.Column(db.DateTime, default=datetime.utcnow)
    expected_date = db.Column(db.DateTime, nullable=True)

    # --------------------------------------------------------
    #   العملة والمالية
    # --------------------------------------------------------

    currency = db.Column(db.String(10), default="SYP", nullable=False)
    exchange_rate = db.Column(db.Float, default=1.0)

    tax_type = db.Column(db.String(20), nullable=True)
    tax_inclusive = db.Column(db.Boolean, default=False)

    discount_type = db.Column(db.String(20), nullable=True)
    rounding_rule = db.Column(db.String(20), nullable=True)

    discount = db.Column(db.Float, default=0)

    tax_rate = db.Column(db.Float, default=15.0)
    tax_amount = db.Column(db.Float, default=0)

    total_amount = db.Column(db.Float, default=0)
    grand_total = db.Column(db.Float, default=0)
    base_amount = db.Column(db.Float, default=0)

    landed_cost_total = db.Column(db.Float, default=0)
    variance_total = db.Column(db.Float, default=0)

    # --------------------------------------------------------
    #   العقود والميزانية
    # --------------------------------------------------------

    budget_line_id = db.Column(db.Integer, nullable=True)
    budget_allocated = db.Column(db.Float, nullable=True)
    budget_used = db.Column(db.Float, nullable=True)

    contract_id = db.Column(db.Integer, nullable=True)
    contract_total = db.Column(db.Float, nullable=True)
    contract_used = db.Column(db.Float, nullable=True)

    # --------------------------------------------------------
    #   شروط الدفع
    # --------------------------------------------------------

    payment_terms = db.Column(db.String(20), default="CASH")
    due_date = db.Column(db.DateTime, nullable=True)

    # --------------------------------------------------------
    #   الملاحظات
    # --------------------------------------------------------

    notes = db.Column(db.Text, nullable=True)
    internal_notes = db.Column(db.Text, nullable=True)

    # --------------------------------------------------------
    #   Metadata
    # --------------------------------------------------------

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    updated_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    cancelled_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    created_by_user = db.relationship("User", foreign_keys=[created_by_id])
    updated_by_user = db.relationship("User", foreign_keys=[updated_by_id])
    cancelled_by_user = db.relationship("User", foreign_keys=[cancelled_by_id])

    # --------------------------------------------------------
    #   العلاقات
    # --------------------------------------------------------

    supplier = db.relationship(
        "Supplier",
        backref=db.backref("purchase_orders", overlaps="purchases")
    )

    warehouse = db.relationship("Warehouse", backref="purchase_orders")

    items = db.relationship(
        "PurchaseOrderItem",
        backref="purchase_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    files = db.relationship(
        "PurchaseOrderFile",
        backref="purchase_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    timeline = db.relationship(
        "PurchaseOrderTimeline",
        backref="purchase_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    receiving_headers = db.relationship(
        "ReceivingHeader",
        backref="purchase_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<PurchaseOrder {self.po_number} - {self.status}>"

    # --------------------------------------------------------
    #   Helpers — Status & Editability
    # --------------------------------------------------------

    @property
    def status_normalized(self):
        return (self.status or "").lower()

    @property
    def is_draft(self):
        return self.status_normalized == "draft"

    @property
    def is_approved(self):
        return self.status_normalized == "approved"

    @property
    def is_partial(self):
        return self.status_normalized == "partial"

    @property
    def is_received(self):
        return self.status_normalized == "received"

    @property
    def is_cancelled(self):
        return self.status_normalized == "cancelled"

    @property
    def is_editable(self):
        return self.status_normalized in ("draft", "approved")

    @property
    def has_any_receiving(self):
        return bool(self.receiving_headers and len(self.receiving_headers) > 0)

    @property
    def is_locked(self):
        if self.status_normalized in ("received", "cancelled"):
            return True
        return self.has_any_receiving

    # --------------------------------------------------------
    #   Helpers — Items & Totals
    # --------------------------------------------------------

    def has_items(self):
        return bool(self.items and len(self.items) > 0)

    def total_ordered_quantity(self):
        return sum((it.quantity or 0) for it in (self.items or []))

    def total_ordered_amount(self):
        return sum(((it.quantity or 0) * (it.unit_price or 0)) for it in (self.items or []))

    def recalc_totals_from_items(self):
        self.total_amount = self.total_ordered_amount()


# ============================================================
#   عناصر أمر الشراء
# ============================================================

class PurchaseOrderItem(db.Model):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        db.Index("idx_poi_order_id", "purchase_order_id"),
    )

    id = db.Column(db.Integer, primary_key=True)

    purchase_order_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_orders.id"),
        nullable=False
    )
    item_id = db.Column(
        db.Integer,
        db.ForeignKey("items.id"),
        nullable=False
    )

    line_number = db.Column(db.Integer, nullable=True)

    unit = db.Column(db.String(20), nullable=True)
    base_unit = db.Column(db.String(20), nullable=True)
    conversion_factor = db.Column(db.Float, nullable=True)

    quantity = db.Column(db.Float, nullable=False, default=1)
    base_quantity = db.Column(db.Float, nullable=True)

    unit_price = db.Column(db.Float, nullable=False, default=0)

    discount = db.Column(db.Float, default=0)
    discount_type = db.Column(db.String(20), nullable=True)

    tax_rate = db.Column(db.Float, default=0)
    tax_type = db.Column(db.String(20), nullable=True)
    tax_amount = db.Column(db.Float, default=0)

    total_price = db.Column(db.Float, nullable=False, default=0)
    description = db.Column(db.Text, nullable=True)

    item_currency = db.Column(db.String(10), nullable=True)
    item_exchange_rate = db.Column(db.Float, nullable=True)

    last_price = db.Column(db.Float, nullable=True)
    avg_price = db.Column(db.Float, nullable=True)
    price_variance = db.Column(db.Float, nullable=True)

    landed_cost = db.Column(db.Float, nullable=True)
    allocated_cost = db.Column(db.Float, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    item = db.relationship("Item")

    def __repr__(self):
        return f"<POItem #{self.id} - PO {self.purchase_order_id}>"

    def to_dict(self):
        return {
            "id": self.id,
            "purchase_order_id": self.purchase_order_id,
            "item_id": self.item_id,
            "line_number": self.line_number,
            "unit": self.unit,
            "base_unit": self.base_unit,
            "conversion_factor": self.conversion_factor,
            "quantity": self.quantity,
            "base_quantity": self.base_quantity,
            "unit_price": self.unit_price,
            "discount": self.discount,
            "discount_type": self.discount_type,
            "tax_rate": self.tax_rate,
            "tax_type": self.tax_type,
            "tax_amount": self.tax_amount,
            "total_price": self.total_price,
            "description": self.description,
            "item_currency": self.item_currency,
            "item_exchange_rate": self.item_exchange_rate,
            "last_price": self.last_price,
            "avg_price": self.avg_price,
            "price_variance": self.price_variance,
            "landed_cost": self.landed_cost,
            "allocated_cost": self.allocated_cost,
            "created_at": self.created_at,
        }


# ============================================================
#   ملفات أمر الشراء
# ============================================================

class PurchaseOrderFile(db.Model):
    __tablename__ = "purchase_order_files"

    id = db.Column(db.Integer, primary_key=True)
    purchase_order_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_orders.id"),
        nullable=False
    )

    filename = db.Column(db.String(255), nullable=False)
    size = db.Column(db.Integer, default=0)
    url = db.Column(db.String(500), nullable=True)

    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


# ============================================================
#   Timeline
# ============================================================

class PurchaseOrderTimeline(db.Model):
    __tablename__ = "purchase_order_timeline"
    __table_args__ = (
        db.Index("idx_pot_order_id", "purchase_order_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    purchase_order_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_orders.id"),
        nullable=False
    )

    action = db.Column(db.String(255), nullable=False)
    note = db.Column(db.Text, nullable=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    before_status = db.Column(db.String(50), nullable=True)
    after_status = db.Column(db.String(50), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
