from extensions import db
from datetime import datetime
import json


class Log(db.Model):
    __tablename__ = "logs"

    id = db.Column(db.Integer, primary_key=True)

    # ------------------------------------------------------------
    # نوع الحدث
    # ------------------------------------------------------------
    event_type = db.Column(db.String(50), nullable=False, index=True)

    # ------------------------------------------------------------
    # المستخدم (قد يكون None)
    # ------------------------------------------------------------
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_logs_user_id"),
        nullable=True,
        index=True
    )
    user = db.relationship("User", lazy="selectin")

    # ------------------------------------------------------------
    # وصف الحدث
    # ------------------------------------------------------------
    action = db.Column(db.String(255), nullable=False, index=True)
    message = db.Column(db.Text, nullable=True)

    # ------------------------------------------------------------
    # الكيان المرتبط بالحدث
    # ------------------------------------------------------------
    entity = db.Column(db.String(120), nullable=True, index=True)
    entity_id = db.Column(db.Integer, nullable=True, index=True)

    # ------------------------------------------------------------
    # بيانات إضافية
    # ------------------------------------------------------------
    ip = db.Column(db.String(100), nullable=True)
    user_agent = db.Column(db.Text, nullable=True)
    endpoint = db.Column(db.String(255), nullable=True)
    method = db.Column(db.String(20), nullable=True)
    raw_data = db.Column(db.Text, nullable=True)

    # ------------------------------------------------------------
    # SaaS Layer
    # ------------------------------------------------------------
    tenant_id = db.Column(db.Integer, index=True)

    # ------------------------------------------------------------
    # timestamps
    # ------------------------------------------------------------
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # ------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------
    EVENT_LABELS = {
        "system": "نظام",
        "security": "أمني",
        "business": "عمليات",
        "crud": "CRUD",
    }

    ENTITY_LABELS = {
        "CUSTOMER": "عميل",
        "SUPPLIER": "مورد",
        "ITEM": "صنف",
        "USER": "مستخدم",
        "PO": "طلب شراء",
        "SO": "طلب بيع",
        "INVENTORY": "مخزون",
    }

    # ------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------
    def to_dict(self):
        return {
            "id": self.id,
            "event_type": self.event_type,
            "event_type_label": self.EVENT_LABELS.get(self.event_type, self.event_type),

            "user_id": self.user_id,
            "user_name": self.user.name if self.user else None,

            "action": self.action,
            "message": self.message,

            "entity": self.entity,
            "entity_label": self.ENTITY_LABELS.get(self.entity, self.entity),
            "entity_id": self.entity_id,

            "ip": self.ip,
            "user_agent": self.user_agent,
            "endpoint": self.endpoint,
            "method": self.method,

            "raw_data": self._parse_raw_data(),

            "tenant_id": self.tenant_id,

            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def _parse_raw_data(self):
        if not self.raw_data:
            return None
        try:
            return json.loads(self.raw_data)
        except Exception:
            return self.raw_data