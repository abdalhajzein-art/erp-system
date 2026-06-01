from datetime import datetime
from extensions import db


class SalesOrderFile(db.Model):
    __tablename__ = "sales_order_files"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    sales_order_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_orders.id", ondelete="CASCADE"),
        nullable=False
    )

    filename = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(500), nullable=False)
    size = db.Column(db.String(50))

    # Metadata
    file_type = db.Column(db.String(50))
    category = db.Column(db.String(50))
    tags = db.Column(db.String(255))

    # Tracking
    uploaded_by = db.Column(db.String(100))
    uploaded_ip = db.Column(db.String(50))
    uploaded_device = db.Column(db.String(255))

    # Notes
    note = db.Column(db.Text)

    # Soft delete
    is_deleted = db.Column(db.Boolean, default=False)

    # Timestamps
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    deleted_at = db.Column(db.DateTime)

    def __repr__(self):
        return f"<SOFile #{self.id} - SO {self.sales_order_id}>"

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "sales_order_id": self.sales_order_id,
            "filename": self.filename,
            "url": self.url,
            "size": self.size,
            "file_type": self.file_type,
            "category": self.category,
            "tags": self.tags,
            "uploaded_by": self.uploaded_by,
            "uploaded_ip": self.uploaded_ip,
            "uploaded_device": self.uploaded_device,
            "note": self.note,
            "uploaded_at": self.uploaded_at,
            "is_deleted": self.is_deleted,
        }