from extensions import db
from datetime import datetime


# ============================================================
# ITEM (MAIN PRODUCT MODEL)
# ============================================================
class Item(db.Model):
    __tablename__ = "items"

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------
    # Core Identity
    # -----------------------------
    name = db.Column(db.String(255), nullable=False)
    normalized_name = db.Column(db.String(255), index=True)
    code = db.Column(db.String(120))
    sku = db.Column(db.String(120))
    type = db.Column(db.String(50))
    behavior = db.Column(db.String(50))

    # -----------------------------
    # Units
    # -----------------------------
    base_unit = db.Column(db.String(50))

    # -----------------------------
    # Weight / Volume
    # -----------------------------
    has_weight = db.Column(db.Boolean, default=False)
    has_volume = db.Column(db.Boolean, default=False)

    # -----------------------------
    # Behavior Flags
    # -----------------------------
    is_composite = db.Column(db.Boolean, default=False)
    is_expirable = db.Column(db.Boolean, default=False)
    is_batch_tracked = db.Column(db.Boolean, default=False)
    is_serial_tracked = db.Column(db.Boolean, default=False)

    # -----------------------------
    # Pricing
    # -----------------------------
    base_price = db.Column(db.Float, default=0)
    cost_price = db.Column(db.Float, default=0)

    # -----------------------------
    # Lifecycle Status
    # -----------------------------
    status = db.Column(db.String(20), default="active", nullable=False)

    # -----------------------------
    # Multi‑Tenant (SaaS Ready)
    # -----------------------------
    tenant_id = db.Column(db.Integer, nullable=True, index=True)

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
    # Relationships (Enterprise)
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
        return f"<Item {self.id} - {self.name} ({self.status})>"

    # -----------------------------
    # Unified to_dict()
    # -----------------------------
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "normalized_name": self.normalized_name,
            "code": self.code,
            "sku": self.sku,
            "type": self.type,
            "behavior": self.behavior,
            "base_unit": self.base_unit,

            "has_weight": self.has_weight,
            "has_volume": self.has_volume,
            "is_composite": self.is_composite,
            "is_expirable": self.is_expirable,
            "is_batch_tracked": self.is_batch_tracked,
            "is_serial_tracked": self.is_serial_tracked,

            "base_price": self.base_price,
            "cost_price": self.cost_price,

            "status": self.status,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ============================================================
# ITEM UNITS (ENTERPRISE)
# ============================================================
class ItemUnit(db.Model):
    __tablename__ = "item_units"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)

    name = db.Column(db.String(100), nullable=False)
    factor = db.Column(db.Float, nullable=False, default=1.0)
    is_base = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<ItemUnit {self.id} - {self.name} (item {self.item_id})>"

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "name": self.name,
            "factor": self.factor,
            "is_base": self.is_base,
            "created_at": self.created_at,
        }


# ============================================================
# ITEM ATTRIBUTES (ENTERPRISE)
# ============================================================
class ItemAttribute(db.Model):
    __tablename__ = "item_attributes"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)

    key = db.Column(db.String(120), nullable=False)
    type = db.Column(db.String(50), default="text")  # text / number / select / ...
    value = db.Column(db.String(255))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<ItemAttribute {self.id} - {self.key} (item {self.item_id})>"

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "key": self.key,
            "type": self.type,
            "value": self.value,
            "created_at": self.created_at,
        }