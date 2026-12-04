from datetime import datetime
from extensions import db
import json


# ============================================================
#   CUSTOMER MODEL
# ============================================================
class Customer(db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------
    # BASIC FIELDS
    # -----------------------------
    name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(50))
    address = db.Column(db.String(255))
    notes = db.Column(db.Text)
    email = db.Column(db.String(255))

    # -----------------------------
    # CLASSIFICATION
    # -----------------------------
    type = db.Column(db.String(50), default="individual")
    status = db.Column(db.String(50), default="active")
    tags = db.Column(db.String(255))
    grade = db.Column(db.String(10), default="c")
    is_recent = db.Column(db.Boolean, default=False)

    # -----------------------------
    # DYNAMIC FIELDS
    # -----------------------------
    dynamic_fields = db.Column(db.Text, default="{}")

    # -----------------------------
    # LEGACY FIELDS
    # -----------------------------
    specialty = db.Column(db.String(150))
    clinic_phone = db.Column(db.String(50))
    clinic_address = db.Column(db.String(255))

    company_name = db.Column(db.String(150))
    registration = db.Column(db.String(100))
    contact_person = db.Column(db.String(150))
    contact_phone = db.Column(db.String(50))

    supply_type = db.Column(db.String(150))
    medical_id = db.Column(db.String(150))

    # -----------------------------
    # SaaS (Multi‑Tenant)
    # -----------------------------
    tenant_id = db.Column(db.Integer, index=True)

    # -----------------------------
    # RELATIONSHIPS
    # -----------------------------
    files = db.relationship(
        "File",
        primaryjoin="and_(File.entity_id==Customer.id, File.entity_type=='customer')",
        foreign_keys="File.entity_id",
        viewonly=True,
        lazy=True
    )

    timeline = db.relationship(
        "CustomerTimeline",
        backref=db.backref("customer", passive_deletes=True),
        cascade="all, delete-orphan",
        lazy=True
    )

    orders = db.relationship(
        "SalesOrder",
        back_populates="customer",
        lazy=True
    )

    # NEW RELATIONSHIP → خدمات الصيانة
    services = db.relationship(
        "CustomerService",
        backref="customer",
        cascade="all, delete-orphan",
        lazy=True
    )

    # -----------------------------
    # TIMESTAMPS
    # -----------------------------
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # -----------------------------
    # SERIALIZATION
    # -----------------------------
    def to_dict(self):
        try:
            dynamic = json.loads(self.dynamic_fields or "{}")
        except Exception:
            dynamic = {}

        return {
            "id": self.id,
            "name": self.name or "",
            "phone": self.phone or "",
            "address": self.address or "",
            "notes": self.notes or "",
            "email": self.email or "",
            "type": self.type,
            "status": self.status,
            "tags": self.tags or "",
            "grade": self.grade,
            "is_recent": self.is_recent,
            "dynamic_fields": dynamic,
            "specialty": self.specialty or "",
            "clinic_phone": self.clinic_phone or "",
            "clinic_address": self.clinic_address or "",
            "company_name": self.company_name or "",
            "registration": self.registration or "",
            "contact_person": self.contact_person or "",
            "contact_phone": self.contact_phone or "",
            "supply_type": self.supply_type or "",
            "medical_id": self.medical_id or "",
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M") if self.created_at else "",
            "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M") if self.updated_at else "",
        }


# ============================================================
#   CUSTOMER SERVICE MODEL — DYNAMIC SERVICE RECORDS
# ============================================================
class CustomerService(db.Model):
    __tablename__ = "customer_services"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)

    # التاريخ الأساسي
    date = db.Column(db.DateTime, default=datetime.utcnow)

    # الحقول الديناميكية (من KG)
    dynamic_fields = db.Column(db.Text, default="{}")

    # مبلغ الخدمة (اختياري)
    total_amount = db.Column(db.Float)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        try:
            dynamic = json.loads(self.dynamic_fields or "{}")
        except Exception:
            dynamic = {}

        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "date": self.date.strftime("%Y-%m-%d %H:%M") if self.date else "",
            "dynamic": dynamic,
            "total_amount": self.total_amount,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }


# ============================================================
#   CUSTOMER TRANSFER LOG
# ============================================================
class CustomerTransferLog(db.Model):
    __tablename__ = "customer_transfers_log"

    id = db.Column(db.Integer, primary_key=True)

    old_customer_id = db.Column(db.Integer, nullable=False)
    new_customer_id = db.Column(db.Integer, nullable=False)
    orders_count = db.Column(db.Integer, default=0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "old_customer_id": self.old_customer_id,
            "new_customer_id": self.new_customer_id,
            "orders_count": self.orders_count,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }