from datetime import datetime
from extensions import db


class StockTransfer(db.Model):
    __tablename__ = "stock_transfers"

    # ==============================
    #   Indexes لتحسين الأداء
    # ==============================
    __table_args__ = (
        db.Index("ix_transfer_item", "item_id"),
        db.Index("ix_transfer_from_wh", "from_warehouse_id"),
        db.Index("ix_transfer_to_wh", "to_warehouse_id"),
        db.Index("ix_transfer_date", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)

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


# -----------------------------------------
# 3) تحديث جدول Inventory بعد كل حركة
# -----------------------------------------
def apply_stock_movement(movement):
    from models.inventory import InventoryItem

    record = InventoryItem.query.filter_by(
        item_id=movement.item_id,
        warehouse_id=movement.warehouse_id
    ).first()

    # إنشاء سجل جديد إذا ما كان موجود
    if not record:
        record = InventoryItem(
            item_id=movement.item_id,
            warehouse_id=movement.warehouse_id,
            on_hand=0,
            min_quantity=0
        )
        db.session.add(record)

    # تحديث الرصيد حسب نوع الحركة
    if movement.movement_type == "IN":
        record.on_hand += movement.quantity
    elif movement.movement_type == "OUT":
        record.on_hand -= movement.quantity

    record.updated_at = datetime.utcnow()
    db.session.commit()