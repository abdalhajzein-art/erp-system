from extensions import db
from datetime import datetime, date


def parse_expiry_date(value):
    """يقبل تاريخ انتهاء كنص ISO (YYYY-MM-DD) أو كائن date، ويعيد date أو None.

    رفع ValueError على صيغة غير مفهومة يجعل الخطأ صريحاً بدل تخزين قيمة خاطئة
    في عمود تاريخ (المرحلة 4 — صرامة القلب المحاسبي والمخزني).
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError("تاريخ الانتهاء يجب أن يكون بصيغة YYYY-MM-DD")


def parse_shelf_life_days(value):
    """عمر افتراضي بالأيام: عدد صحيح موجب أو None. يرفض السالب والنص غير الرقمي."""
    if value is None or value == "":
        return None
    try:
        days = int(float(value))
    except (TypeError, ValueError):
        raise ValueError("العمر الافتراضي يجب أن يكون عددًا صحيحًا بالأيام")
    if days <= 0:
        raise ValueError("العمر الافتراضي يجب أن يكون أكبر من الصفر")
    return days


# ============================================================
# ITEM (ENTERPRISE PRODUCT MODEL)
# ============================================================
class Item(db.Model):
    __tablename__ = "items"

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------
    # Core Identity
    # -----------------------------
    name = db.Column(db.String(255), nullable=False)
    normalized_name = db.Column(db.String(255), nullable=False, index=True)

    # Auto-generated code (ITM-0001)
    code = db.Column(db.String(120), nullable=False, unique=True, index=True)

    # Type / Behavior
    type = db.Column(db.String(50), index=True)
    behavior = db.Column(db.String(50), index=True)

    # -----------------------------
    # Category (Simple Inline Category)
    # -----------------------------
    category_id = db.Column(db.Integer, nullable=True, index=True)

    # -----------------------------
    # Smart Identity
    # -----------------------------
    identity_hash = db.Column(db.String(128), index=True, unique=False)

    # Master Item Family
    master_code = db.Column(db.String(120), index=True)

    # Variant Linking
    variant_of = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=True)

    # Relationship: parent → variants
    variants = db.relationship(
        "Item",
        backref=db.backref("parent", remote_side=[id]),
        lazy="dynamic"
    )

    # -----------------------------
    # Weight / Volume Flags
    # -----------------------------
    has_weight = db.Column(db.Boolean, default=False)
    has_volume = db.Column(db.Boolean, default=False)

    # Actual Weight / Dimensions
    net_weight = db.Column(db.Float)
    gross_weight = db.Column(db.Float)
    volume = db.Column(db.Float)

    length = db.Column(db.Float)
    width = db.Column(db.Float)
    height = db.Column(db.Float)

    # -----------------------------
    # Behavior Flags
    # -----------------------------
    is_composite = db.Column(db.Boolean, default=False)
    is_expirable = db.Column(db.Boolean, default=False)
    is_batch_tracked = db.Column(db.Boolean, default=False)
    is_serial_tracked = db.Column(db.Boolean, default=False)

    # -----------------------------
    # Shelf Life (المرحلة 4) — العمر الافتراضي للصنف بالأيام وتاريخ انتهاء
    # صريح للصنف (لما يُتتبع بلا دفعات). ترقية آمنة عند الإقلاع (app.py /
    # wsgi.py) وترحيل Alembic g1b7d3e8f2a4 تضيف العمودين لقواعد قائمة.
    # -----------------------------
    shelf_life_days = db.Column(db.Integer, nullable=True)
    expiry_date = db.Column(db.Date, nullable=True)

    # -----------------------------
    # Pricing
    # -----------------------------
    base_price = db.Column(db.Float, default=0)
    cost_price = db.Column(db.Float, default=0)

    # -----------------------------
    # Lifecycle Status
    # -----------------------------
    status = db.Column(db.String(20), default="active", nullable=False, index=True)

    # -----------------------------
    # Multi‑Tenant
    # -----------------------------
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    # -----------------------------
    # Sector Dynamic Fields (PR #4) — حقول قطاع الشركة التي تخص الصنف
    # (يقررها core/dna/sector_fields.py من SectorContext) بقيم نظيفة فقط.
    # -----------------------------
    dynamic_fields = db.Column(db.JSON, default=dict)

    # -----------------------------
    # Timestamps
    # -----------------------------
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # -----------------------------
    # Relationships
    # -----------------------------
    units = db.relationship(
        "ItemUnit",
        backref="item",
        lazy="dynamic",
        cascade="all, delete-orphan"
    )

    attributes = db.relationship(
        "ItemAttribute",
        backref="item",
        lazy="dynamic",
        cascade="all, delete-orphan"
    )

    # -----------------------------
    # Representation
    # -----------------------------
    def __repr__(self):
        return f"<Item {self.code} - {self.name} ({self.status})>"

    # -----------------------------
    # Unified to_dict()
    # -----------------------------
    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "normalized_name": self.normalized_name,
            "type": self.type,
            "behavior": self.behavior,

            "category_id": self.category_id,

            "identity_hash": self.identity_hash,
            "master_code": self.master_code,
            "variant_of": self.variant_of,

            "has_weight": self.has_weight,
            "has_volume": self.has_volume,

            "net_weight": self.net_weight,
            "gross_weight": self.gross_weight,
            "volume": self.volume,
            "length": self.length,
            "width": self.width,
            "height": self.height,

            "is_composite": self.is_composite,
            "is_expirable": self.is_expirable,
            "is_batch_tracked": self.is_batch_tracked,
            "is_serial_tracked": self.is_serial_tracked,

            "shelf_life_days": self.shelf_life_days,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,

            "base_price": self.base_price,
            "cost_price": self.cost_price,

            "status": self.status,
            "tenant_id": self.tenant_id,
            "dynamic_fields": self.dynamic_fields or {},
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ============================================================
# ITEM UNITS (NOW MULTI‑TENANT)
# ============================================================
class ItemUnit(db.Model):
    __tablename__ = "item_units"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)

    name = db.Column(db.String(100), nullable=False)
    factor = db.Column(db.Float, nullable=False, default=1.0)
    is_base = db.Column(db.Boolean, default=False)

    # 🔥 Multi‑Tenant FIX
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("item_id", "name", name="uq_itemunit_name"),
        db.UniqueConstraint("item_id", "factor", name="uq_itemunit_factor"),
    )

    def __repr__(self):
        return f"<ItemUnit {self.name} x{self.factor} (item {self.item_id})>"

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "name": self.name,
            "factor": self.factor,
            "is_base": self.is_base,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
        }


# ============================================================
# ITEM ATTRIBUTES (NOW MULTI‑TENANT)
# ============================================================
class ItemAttribute(db.Model):
    __tablename__ = "item_attributes"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)

    key = db.Column(db.String(120), nullable=False)
    type = db.Column(db.String(50), default="text")
    value = db.Column(db.String(255))

    # 🔥 Multi‑Tenant FIX
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("item_id", "key", name="uq_itemattribute_key"),
    )

    def __repr__(self):
        return f"<ItemAttribute {self.key} (item {self.item_id})>"

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "key": self.key,
            "type": self.type,
            "value": self.value,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
        }


# ============================================================
# PENDING ITEM DELETION QUEUE
# ============================================================
class PendingItemDeletion(db.Model):
    __tablename__ = "pending_item_deletions"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<PendingItemDeletion item_id={self.item_id}>"