from extensions import db
from datetime import datetime


class UserBehavior(db.Model):
    __tablename__ = "user_behavior"

    id = db.Column(db.Integer, primary_key=True)

    # المستخدم (قد يكون None إذا لم يكن هناك مستخدم)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_userbehavior_user_id"),
        nullable=True,
        index=True
    )
    user = db.relationship("User")

    # الصلاحية التي حاول الوصول إليها
    permission_code = db.Column(db.String(120), nullable=False, index=True)

    # هل تم السماح أم الرفض
    is_allowed = db.Column(db.Boolean, default=False, index=True)

    # هل الصلاحية حساسة
    is_sensitive = db.Column(db.Boolean, default=False, index=True)

    # مستوى التأثير (LOW / MEDIUM / HIGH / CRITICAL)
    impact = db.Column(db.String(50), nullable=True, index=True)

    # القناة (SALES / STOCK / FINANCE / USERS / SYSTEM ...)
    channel = db.Column(db.String(50), nullable=True, index=True)

    # بيانات إضافية
    ip = db.Column(db.String(100), nullable=True)
    user_agent = db.Column(db.Text, nullable=True)
    geo_location = db.Column(db.String(255), nullable=True)

    # بيانات الطلب
    endpoint = db.Column(db.String(255), nullable=True)
    method = db.Column(db.String(20), nullable=True)
    raw_data = db.Column(db.Text, nullable=True)

    # SaaS Layer
    tenant_id = db.Column(db.Integer, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "permission_code": self.permission_code,
            "is_allowed": self.is_allowed,
            "is_sensitive": self.is_sensitive,
            "impact": self.impact,
            "channel": self.channel,
            "ip": self.ip,
            "user_agent": self.user_agent,
            "geo_location": self.geo_location,
            "endpoint": self.endpoint,
            "method": self.method,
            "raw_data": self.raw_data,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }