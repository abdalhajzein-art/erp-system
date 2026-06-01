from extensions import db
from datetime import datetime

class CustomerTimeline(db.Model):
    __tablename__ = "customer_timeline"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False
    )

    # -----------------------------
    # BASIC FIELDS
    # -----------------------------
    title = db.Column(db.String(255), nullable=False)
    text = db.Column(db.Text, nullable=False)

    # -----------------------------
    # NEW ANALYTICS FIELDS
    # -----------------------------
    type = db.Column(db.String(50))        # call, whatsapp, email, sms, visit, note
    channel = db.Column(db.String(50))     # inbound, outbound
    user_id = db.Column(db.Integer)        # الموظف الذي قام بالتواصل
    priority = db.Column(db.String(20))    # low, medium, high
    sentiment = db.Column(db.String(20))   # positive, neutral, negative

    # -----------------------------
    # MULTI‑TENANT
    # -----------------------------
    tenant_id = db.Column(db.Integer, nullable=True)

    # -----------------------------
    # TIMESTAMPS
    # -----------------------------
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "title": self.title,
            "text": self.text,
            "type": self.type,
            "channel": self.channel,
            "user_id": self.user_id,
            "priority": self.priority,
            "sentiment": self.sentiment,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }