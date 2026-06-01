from datetime import datetime
from extensions import db
from sqlalchemy import and_
from modules.files.models.files_model import File

class Supplier(db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------
    # BASIC FIELDS
    # -----------------------------
    name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(50))
    address = db.Column(db.String(255))
    notes = db.Column(db.Text)
    email = db.Column(db.String(255))

    is_archived = db.Column(db.Boolean, default=False)

    # -----------------------------
    # CLASSIFICATION
    # -----------------------------
    type = db.Column(db.String(50), default="company")
    status = db.Column(db.String(50), default="active")
    tags = db.Column(db.String(255))
    grade = db.Column(db.String(10), default="c")
    is_recent = db.Column(db.Boolean, default=False)

    # -----------------------------
    # DYNAMIC FIELDS (🔥 JSON حقيقي)
    # -----------------------------
    dynamic_fields = db.Column(db.JSON, default=dict)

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

    tenant_id = db.Column(db.Integer, index=True)

    # -----------------------------
    # RELATIONSHIPS
    # -----------------------------
    files = db.relationship(
        File,
        primaryjoin=and_(File.entity_id == id, File.entity_type == "supplier"),
        foreign_keys=[File.entity_id],
        viewonly=True,
        lazy="selectin"
    )

    timeline = db.relationship(
        "SupplierTimeline",
        backref=db.backref("supplier", passive_deletes=True),
        cascade="all, delete-orphan",
        lazy=True
    )

    purchases = db.relationship(
        "PurchaseOrder",
        back_populates="supplier",
        lazy=True
    )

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

            "dynamic_fields": self.dynamic_fields or {},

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