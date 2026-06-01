from datetime import datetime
from extensions import db


class Warehouse(db.Model):
    __tablename__ = "warehouses"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(200), nullable=False)
    location = db.Column(db.String(300))
    notes = db.Column(db.String(500))

    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    is_archived = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    transfers_from = db.relationship(
        "StockTransfer",
        foreign_keys="StockTransfer.from_warehouse_id",
        back_populates="from_warehouse_rel",
        lazy=True
    )

    transfers_to = db.relationship(
        "StockTransfer",
        foreign_keys="StockTransfer.to_warehouse_id",
        back_populates="to_warehouse_rel",
        lazy=True
    )