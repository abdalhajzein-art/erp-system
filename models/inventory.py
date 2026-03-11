from extensions import db
from datetime import datetime
from models.stock_movement import StockMovement
from models.stock_transfer import StockTransfer


class InventoryItem(db.Model):
    __tablename__ = "inventory"

    # ==============================
    #   Index لتحسين الأداء
    # ==============================
    __table_args__ = (
        db.Index(
            "ix_inventory_item_wh_tenant",
            "item_id",
            "warehouse_id",
            "tenant_id"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------
    # Relations
    # -----------------------------
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=True)

    item = db.relationship("Item")
    warehouse = db.relationship("Warehouse")

    # -----------------------------
    # Quantities (ERP Style)
    # -----------------------------
    on_hand = db.Column(db.Float, default=0)
    reserved = db.Column(db.Float, default=0)
    incoming = db.Column(db.Float, default=0)
    min_quantity = db.Column(db.Float, default=0)

    # -----------------------------
    # SaaS (Multi‑Tenant)
    # -----------------------------
    tenant_id = db.Column(db.Integer, nullable=True, index=True)

    # -----------------------------
    # Timestamps
    # -----------------------------
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # -----------------------------
    # Helpers
    # -----------------------------
    @property
    def available(self) -> float:
        return (self.on_hand or 0) - (self.reserved or 0)

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "warehouse_id": self.warehouse_id,
            "on_hand": self.on_hand,
            "reserved": self.reserved,
            "incoming": self.incoming,
            "min_quantity": self.min_quantity,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "available": self.available,
        }

    # ==============================
    #   دوال إدارة المخزون (ERP)
    # ==============================
    # ملاحظة: بدون commit داخل الدوال

    def apply_in(self, qty, ref_type, ref_id):
        self.on_hand += qty

        movement = StockMovement(
            item_id=self.item_id,
            warehouse_id=self.warehouse_id,
            movement_type="IN",
            quantity=qty,
            reference_type=ref_type,
            reference_id=ref_id,
            created_at=datetime.utcnow()
        )
        db.session.add(movement)

    def apply_out(self, qty, ref_type, ref_id):
        if self.on_hand < qty:
            raise ValueError("❌ لا يمكن صرف كمية أكبر من الرصيد الفعلي")

        self.on_hand -= qty

        movement = StockMovement(
            item_id=self.item_id,
            warehouse_id=self.warehouse_id,
            movement_type="OUT",
            quantity=-qty,
            reference_type=ref_type,
            reference_id=ref_id,
            created_at=datetime.utcnow()
        )
        db.session.add(movement)

    def apply_rsv(self, qty, ref_type, ref_id):
        if self.available < qty:
            raise ValueError("❌ لا يمكن حجز كمية أكبر من المتاح")

        self.reserved += qty

        movement = StockMovement(
            item_id=self.item_id,
            warehouse_id=self.warehouse_id,
            movement_type="RSV",
            quantity=qty,
            reference_type=ref_type,
            reference_id=ref_id,
            created_at=datetime.utcnow()
        )
        db.session.add(movement)

    def apply_urs(self, qty, ref_type, ref_id):
        if self.reserved < qty:
            raise ValueError("❌ لا يمكن إلغاء حجز أكثر من المحجوز")

        self.reserved -= qty

        movement = StockMovement(
            item_id=self.item_id,
            warehouse_id=self.warehouse_id,
            movement_type="URS",
            quantity=-qty,
            reference_type=ref_type,
            reference_id=ref_id,
            created_at=datetime.utcnow()
        )
        db.session.add(movement)

    def apply_com(self, qty, ref_type, ref_id):
        if self.reserved < qty:
            raise ValueError("❌ لا يمكن تسليم كمية أكبر من المحجوز")

        self.reserved -= qty
        self.on_hand -= qty

        movement = StockMovement(
            item_id=self.item_id,
            warehouse_id=self.warehouse_id,
            movement_type="COM",
            quantity=-qty,
            reference_type=ref_type,
            reference_id=ref_id,
            created_at=datetime.utcnow()
        )
        db.session.add(movement)

    def apply_transfer(self, to_warehouse_id, qty):
        if self.on_hand < qty:
            raise ValueError("❌ لا يمكن تحويل كمية أكبر من الرصيد الفعلي")

        transfer = StockTransfer(
            item_id=self.item_id,
            from_warehouse_id=self.warehouse_id,
            to_warehouse_id=to_warehouse_id,
            quantity=qty,
            note="تحويل مخزون",
            created_at=datetime.utcnow()
        )
        db.session.add(transfer)

        # OUT من المستودع الحالي
        self.apply_out(qty, "TRANSFER", transfer.id)

        # IN إلى المستودع الجديد
        target = InventoryItem.query.filter_by(
            item_id=self.item_id,
            warehouse_id=to_warehouse_id
        ).first()

        if not target:
            target = InventoryItem(
                item_id=self.item_id,
                warehouse_id=to_warehouse_id,
                on_hand=0,
                reserved=0,
                incoming=0
            )
            db.session.add(target)

        target.apply_in(qty, "TRANSFER", transfer.id)

        return transfer