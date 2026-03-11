from datetime import datetime
from extensions import db


class StockMovement(db.Model):
    __tablename__ = "stock_movements"

    __table_args__ = (
        db.Index("ix_movement_item_wh", "item_id", "warehouse_id"),
        db.Index("ix_movement_type", "movement_type"),
        db.Index("ix_movement_date", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------------------
    # Relations
    # -----------------------------------------
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=True)

    # -----------------------------------------
    # Movement Type
    # -----------------------------------------
    movement_type = db.Column(db.String(20), nullable=False)
    # القيم المسموحة (منطقياً):
    # IN   → زيادة on_hand (استلام شراء، تصحيح، تحويل داخلي)
    # OUT  → نقص on_hand (تسليم بيع، هدر، تحويل داخلي)
    # RSV  → زيادة reserved (حجز لأمر بيع)
    # URS  → نقص reserved (فك حجز)
    # COM  → تحويل حجز إلى خروج فعلي (reserved--, on_hand--)

    quantity = db.Column(db.Float, nullable=False)

    # -----------------------------------------
    # Optional Linking (SO / PO / Transfer)
    # -----------------------------------------
    reference_id = db.Column(db.Integer, nullable=True)
    reference_type = db.Column(db.String(50), nullable=True)

    # -----------------------------------------
    # Reservation Token (لعمليات الحجز)
    # -----------------------------------------
    reservation_token = db.Column(db.String(100), nullable=True)

    # -----------------------------------------
    # Notes & Timestamp
    # -----------------------------------------
    note = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # -----------------------------------------
    # ORM Relations
    # -----------------------------------------
    item = db.relationship("Item")
    warehouse = db.relationship("Warehouse")

    def __repr__(self):
        return f"<StockMovement {self.movement_type} item={self.item_id} qty={self.quantity}>"

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "warehouse_id": self.warehouse_id,
            "supplier_id": self.supplier_id,
            "movement_type": self.movement_type,
            "quantity": self.quantity,
            "reference_id": self.reference_id,
            "reference_type": self.reference_type,
            "reservation_token": self.reservation_token,
            "note": self.note,
            "created_at": self.created_at,
        }