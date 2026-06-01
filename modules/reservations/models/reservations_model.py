from datetime import datetime
from extensions import db

STATUS_ACTIVE = "ACTIVE"
STATUS_CANCELLED = "CANCELLED"


class Reservation(db.Model):
    __tablename__ = "reservations"

    id = db.Column(db.Integer, primary_key=True)

    order_item_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_order_items.id", ondelete="CASCADE"),
        nullable=False
    )

    item_id = db.Column(
        db.Integer,
        db.ForeignKey("items.id"),
        nullable=False
    )

    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("warehouses.id"),
        nullable=False
    )

    qty = db.Column(db.Float, nullable=False)

    status = db.Column(db.String(20), default=STATUS_ACTIVE)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    tenant_id = db.Column(db.Integer, nullable=False)

    # Relationships
    order_item = db.relationship("SalesOrderItem", lazy="joined")
    item = db.relationship("Item", lazy="joined")
    warehouse = db.relationship("Warehouse", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "order_item_id": self.order_item_id,
            "item_id": self.item_id,
            "item_name": self.item.name if self.item else None,
            "warehouse_id": self.warehouse_id,
            "warehouse_name": self.warehouse.name if self.warehouse else None,
            "qty": self.qty,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
        }