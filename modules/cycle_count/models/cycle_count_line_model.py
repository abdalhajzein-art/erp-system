from extensions import db
from datetime import datetime


class CycleCountLine(db.Model):
    __tablename__ = "cycle_count_line"

    id = db.Column(db.Integer, primary_key=True)

    header_id = db.Column(db.Integer, db.ForeignKey("cycle_count_header.id"), nullable=False)

    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)

    system_qty = db.Column(db.Float, nullable=False)
    counted_qty = db.Column(db.Float, nullable=False)
    diff = db.Column(db.Float, nullable=False)

    status = db.Column(db.String(20), default="DRAFT", nullable=False)

    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    item = db.relationship("Item")

    def to_dict(self):
        return {
            "id": self.id,
            "header_id": self.header_id,
            "item_id": self.item_id,
            "item_name": self.item.name if self.item else None,
            "system_qty": self.system_qty,
            "counted_qty": self.counted_qty,
            "diff": self.diff,
            "status": self.status,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }