from extensions import db
from datetime import datetime

class Session(db.Model):
    __tablename__ = "sessions"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_sessions_user_id"),
        nullable=False
    )
    user = db.relationship("User")

    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(255))

    # SaaS Layer
    tenant_id = db.Column(db.Integer, index=True)

    login_at = db.Column(db.DateTime, default=datetime.utcnow)
    logout_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "tenant_id": self.tenant_id,
            "login_at": self.login_at.strftime("%Y-%m-%d %H:%M"),
            "logout_at": self.logout_at.strftime("%Y-%m-%d %H:%M") if self.logout_at else None
        }