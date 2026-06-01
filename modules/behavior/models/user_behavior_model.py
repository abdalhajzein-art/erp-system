from extensions import db
from datetime import datetime


class UserBehavior(db.Model):
    __tablename__ = "user_behavior"

    id = db.Column(db.Integer, primary_key=True)

    # ------------------------------------------------------------
    # نوع الحدث
    # access   → محاولة وصول لصلاحية
    # system   → حدث نظامي (login, logout, session, role change)
    # business → حدث تجاري (PO, SO, Item, Customer...)
    # ------------------------------------------------------------
    event_type = db.Column(db.String(50), nullable=False, index=True)

    # ------------------------------------------------------------
    # المستخدم (قد يكون None)
    # ------------------------------------------------------------
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_userbehavior_user_id"),
        nullable=True,
        index=True
    )
    user = db.relationship("User", lazy="selectin")

    # ------------------------------------------------------------
    # Access Behavior Fields
    # ------------------------------------------------------------
    permission_code = db.Column(db.String(120), nullable=True, index=True)
    is_allowed = db.Column(db.Boolean, nullable=True, index=True)
    is_sensitive = db.Column(db.Boolean, nullable=True, index=True)
    impact = db.Column(db.String(50), nullable=True, index=True)
    channel = db.Column(db.String(50), nullable=True, index=True)

    # ------------------------------------------------------------
    # System Behavior Fields
    # ------------------------------------------------------------
    system_action = db.Column(db.String(120), nullable=True, index=True)
    system_message = db.Column(db.Text, nullable=True)

    # ------------------------------------------------------------
    # Business Behavior Fields
    # ------------------------------------------------------------
    entity = db.Column(db.String(120), nullable=True, index=True)   # مثل: CUSTOMER / ITEM / PO
    entity_id = db.Column(db.Integer, nullable=True, index=True)
    action = db.Column(db.String(120), nullable=True, index=True)   # مثل: CREATE / UPDATE / DELETE
    details = db.Column(db.Text, nullable=True)

    # ------------------------------------------------------------
    # Request Metadata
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

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    # ------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------
    def to_dict(self):
        return {
            "id": self.id,
            "event_type": self.event_type,
            "user_id": self.user_id,

            # Access
            "permission_code": self.permission_code,
            "is_allowed": self.is_allowed,
            "is_sensitive": self.is_sensitive,
            "impact": self.impact,
            "channel": self.channel,

            # System
            "system_action": self.system_action,
            "system_message": self.system_message,

            # Business
            "entity": self.entity,
            "entity_id": self.entity_id,
            "action": self.action,
            "details": self.details,

            # Request
            "ip": self.ip,
            "user_agent": self.user_agent,
            "endpoint": self.endpoint,
            "method": self.method,
            "raw_data": self.raw_data,

            "tenant_id": self.tenant_id,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }