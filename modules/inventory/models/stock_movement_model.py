from datetime import datetime
from extensions import db


class StockMovement(db.Model):
    __tablename__ = "stock_movements"

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------------------
    # Tenant Isolation
    # -----------------------------------------
    tenant_id = db.Column(db.Integer, index=True, nullable=False)

    # -----------------------------------------
    # Core fields
    # -----------------------------------------
    item_id = db.Column(db.Integer, nullable=False)
    warehouse_id = db.Column(db.Integer, nullable=False)

    movement_type = db.Column(db.String(20), nullable=False)   # IN / OUT / RSV / URS / COM / TRANSFER
    quantity = db.Column(db.Float, nullable=False)

    reference_id = db.Column(db.Integer, nullable=True)
    reference_type = db.Column(db.String(50), nullable=True)

    # -----------------------------------------
    # Supplier link (FIXED)
    # -----------------------------------------
    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=True
    )

    # -----------------------------------------
    # Notes / Description
    # -----------------------------------------
    note = db.Column(db.String(255), nullable=True)

    # -----------------------------------------
    # Stock Before/After Movement
    # -----------------------------------------
    on_hand_before = db.Column(db.Float, nullable=True)
    on_hand_after = db.Column(db.Float, nullable=True)

    # -----------------------------------------
    # Reversal Support
    # -----------------------------------------
    is_reversed = db.Column(db.Boolean, default=False)
    reversed_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<StockMovement {self.movement_type} item={self.item_id} qty={self.quantity}>"

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "item_id": self.item_id,
            "warehouse_id": self.warehouse_id,
            "supplier_id": self.supplier_id,
            "movement_type": self.movement_type,
            "quantity": self.quantity,
            "reference_id": self.reference_id,
            "reference_type": (self.reference_type or "").lower(),
            "note": self.note,
            "on_hand_before": self.on_hand_before,
            "on_hand_after": self.on_hand_after,
            "is_reversed": self.is_reversed,
            "reversed_at": self.reversed_at,
            "created_at": self.created_at,
        }