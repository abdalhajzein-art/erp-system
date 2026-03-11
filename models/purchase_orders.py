from datetime import datetime, timedelta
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

    id = db.Column(db.Integer, primary_key=True)

    # رقم أمر شراء احترافي
    po_number = db.Column(db.String(50), unique=True, nullable=False)

    # نوع أمر الشراء: STANDARD / SERVICE / BLANKET / RETURN / CONTRACT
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

    # DRAFT / APPROVED / RECEIVED / CANCELLED
    status = db.Column(db.String(50), default="DRAFT")

    order_date = db.Column(db.DateTime, default=datetime.utcnow)
    expected_date = db.Column(db.DateTime, nullable=True)

    # العملة
    currency = db.Column(
        db.String(10),
        default="SYP",   # العملة الافتراضية
        nullable=False
    )

    # سعر الصرف مقابل العملة الأساسية للنظام
    exchange_rate = db.Column(db.Float, default=1.0)

    # الخصم على مستوى الطلب
    discount = db.Column(db.Float, default=0)

    # الضريبة
    tax_rate = db.Column(db.Float, default=15.0)  # نسبة الضريبة %
    tax_amount = db.Column(db.Float, default=0)

    # الإجمالي قبل الضريبة
    total_amount = db.Column(db.Float, default=0)

    # الإجمالي النهائي بعد الضريبة والخصم
    grand_total = db.Column(db.Float, default=0)

    # القيمة بالعملة الأساسية للنظام (بعد تطبيق سعر الصرف)
    base_amount = db.Column(db.Float, default=0)

    # شروط الدفع: CASH / NET30 / NET60 / ...
    payment_terms = db.Column(db.String(20), default="CASH")

    # تاريخ الاستحقاق
    due_date = db.Column(db.DateTime, nullable=True)

    # ربط مع بند ميزانية (اختياري)
    budget_line_id = db.Column(db.Integer, nullable=True)

    # ربط مع عقد مورد (اختياري)
    contract_id = db.Column(db.Integer, nullable=True)

    # معلومات الموافقة (Workflow أساسي)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)

    # ملاحظات
    notes = db.Column(db.Text, nullable=True)
    internal_notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # العلاقات
    supplier = db.relationship("Supplier", backref="purchase_orders")
    warehouse = db.relationship("Warehouse", backref="purchase_orders")

    items = db.relationship(
        "PurchaseOrderItem",
        backref="purchase_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # ملفات
    files = db.relationship(
        "PurchaseOrderFile",
        backref="purchase_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    # Timeline
    timeline = db.relationship(
        "PurchaseOrderTimeline",
        backref="purchase_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<PurchaseOrder {self.po_number} - {self.status}>"

    def to_dict(self):
        return {
            "id": self.id,
            "po_number": self.po_number,
            "po_type": self.po_type,
            "supplier_id": self.supplier_id,
            "warehouse_id": self.warehouse_id,
            "status": self.status,
            "order_date": self.order_date,
            "expected_date": self.expected_date,
            "currency": self.currency,
            "exchange_rate": self.exchange_rate,
            "discount": self.discount,
            "tax_rate": self.tax_rate,
            "tax_amount": self.tax_amount,
            "total_amount": self.total_amount,
            "grand_total": self.grand_total,
            "base_amount": self.base_amount,
            "payment_terms": self.payment_terms,
            "due_date": self.due_date,
            "budget_line_id": self.budget_line_id,
            "contract_id": self.contract_id,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "notes": self.notes,
            "internal_notes": self.internal_notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ============================================================
#   عناصر أمر الشراء
# ============================================================

class PurchaseOrderItem(db.Model):
    __tablename__ = "purchase_order_items"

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

    # رقم السطر داخل أمر الشراء
    line_number = db.Column(db.Integer, nullable=True)

    # وحدة القياس (قطعة، كغ، صندوق...)
    unit = db.Column(db.String(20), nullable=True)

    quantity = db.Column(db.Float, nullable=False, default=1)
    unit_price = db.Column(db.Float, nullable=False, default=0)

    # خصم على مستوى الصنف
    discount = db.Column(db.Float, default=0)

    # نسبة الضريبة على مستوى الصنف (اختياري)
    tax_rate = db.Column(db.Float, default=0)
    tax_amount = db.Column(db.Float, default=0)

    total_price = db.Column(db.Float, nullable=False, default=0)

    # وصف الصنف داخل أمر الشراء (قد يختلف عن اسم الصنف في الـ Master)
    description = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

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
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "discount": self.discount,
            "tax_rate": self.tax_rate,
            "tax_amount": self.tax_amount,
            "total_price": self.total_price,
            "description": self.description,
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

    id = db.Column(db.Integer, primary_key=True)
    purchase_order_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_orders.id"),
        nullable=False
    )

    action = db.Column(db.String(255), nullable=False)
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)