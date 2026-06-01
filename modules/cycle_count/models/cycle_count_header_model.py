from extensions import db
from datetime import datetime
from flask_login import current_user


class CycleCountHeader(db.Model):
    __tablename__ = "cycle_count_header"

    id = db.Column(db.Integer, primary_key=True)

    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)

    status = db.Column(db.String(20), default="DRAFT", nullable=False)
    note = db.Column(db.String(500))

    counted_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    warehouse = db.relationship("Warehouse")
    lines = db.relationship("CycleCountLine", backref="header", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "warehouse_id": self.warehouse_id,
            "warehouse_name": self.warehouse.name if self.warehouse else None,
            "status": self.status,
            "note": self.note,
            "counted_by": self.counted_by,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }