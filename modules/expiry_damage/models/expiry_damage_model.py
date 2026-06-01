from extensions import db
from datetime import datetime


class ExpiryDamage(db.Model):
    __tablename__ = "expiry_damage"

    id = db.Column(db.Integer, primary_key=True)

    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)

    qty = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(20), nullable=False)  # EXPIRY / DAMAGE

    status = db.Column(db.String(20), default="DRAFT", nullable=False)
    note = db.Column(db.String(500))

    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    item = db.relationship("Item")
    warehouse = db.relationship("Warehouse")

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "warehouse_id": self.warehouse_id,
            "qty": self.qty,
            "reason": self.reason,
            "status": self.status,
            "note": self.note,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "item_name": self.item.name if self.item else None,
            "warehouse_name": self.warehouse.name if self.warehouse else None,
        }