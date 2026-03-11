from extensions import db
from datetime import datetime

class CustomerTimeline(db.Model):
    __tablename__ = "customer_timeline"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", name="fk_timeline_customer_id"),
        nullable=False
    )

    title = db.Column(db.String(255), nullable=False)
    text = db.Column(db.Text, nullable=False)

    tenant_id = db.Column(db.Integer, nullable=True)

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
            "tenant_id": self.tenant_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }