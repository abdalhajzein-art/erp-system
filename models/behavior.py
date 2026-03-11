from extensions import db
from datetime import datetime

class Behavior(db.Model):
    __tablename__ = "behavior"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_behavior_user_id"),
        nullable=True
    )
    user = db.relationship("User")

    action = db.Column(db.String(255), nullable=False)
    page = db.Column(db.String(255), nullable=True)
    extra = db.Column(db.Text, nullable=True)

    # SaaS Layer
    tenant_id = db.Column(db.Integer, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "action": self.action,
            "page": self.page,
            "extra": self.extra,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M")
        }