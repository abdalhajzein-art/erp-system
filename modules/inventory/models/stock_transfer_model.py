from datetime import datetime
from extensions import db


class StockTransfer(db.Model):
    __tablename__ = "stock_transfers"

    __table_args__ = (
        db.Index("ix_transfer_item", "item_id"),
        db.Index("ix_transfer_from_wh", "from_warehouse_id"),
        db.Index("ix_transfer_to_wh", "to_warehouse_id"),
        db.Index("ix_transfer_date", "created_at"),
        db.Index("ix_transfer_tenant", "tenant_id"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------------------
    # Tenant Isolation
    # -----------------------------------------
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)

    from_warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)
    to_warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)

    quantity = db.Column(db.Float, nullable=False)
    note = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    item = db.relationship("Item")

    from_warehouse_rel = db.relationship(
        "Warehouse",
        foreign_keys=[from_warehouse_id],
        back_populates="transfers_from"
    )

    to_warehouse_rel = db.relationship(
        "Warehouse",
        foreign_keys=[to_warehouse_id],
        back_populates="transfers_to"
    )

    def __repr__(self):
        return f"<StockTransfer item={self.item_id} qty={self.quantity} from={self.from_warehouse_id} to={self.to_warehouse_id}>"