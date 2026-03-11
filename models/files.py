from extensions import db
from datetime import datetime


class CustomerFile(db.Model):
    __tablename__ = "customer_files"

    id = db.Column(db.Integer, primary_key=True)

    # عند حذف العميل → تُحذف الملفات تلقائيًا
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False
    )

    name = db.Column(db.String(255), nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    mimetype = db.Column(db.String(100), nullable=False)

    # الحجم رقم وليس نص
    size = db.Column(db.Integer, nullable=False)

    # SaaS Layer
    tenant_id = db.Column(db.Integer, index=True)

    # timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "size": self.size,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
            "url": f"/customers/api/file/{self.id}/download"
        }