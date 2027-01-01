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
    # Costing (المرحلة 4) — كل حركة تحمل تكلفتها:
    # unit_cost  تكلفة الوحدة (تكلفة الاستلام للدخول، المتوسط المتحرك للخروج،
    #            التكلفة الأصلية للحركة المعكوسة؛ 0 للحجز وفكّه)
    # total_cost إجمالي تكلفة الحركة = الكمية × تكلفة الوحدة
    # المصدر الواحد للمعادلات: inventory_engine/costing.py
    # -----------------------------------------
    unit_cost = db.Column(db.Float, default=0)
    total_cost = db.Column(db.Float, default=0)

    # -----------------------------------------
    # Reversal Support
    # -----------------------------------------
    is_reversed = db.Column(db.Boolean, default=False)
    reversed_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # الأنواع التي تزيد الرصيد الفعلي / تنقصه / لا تؤثر فيه
    INBOUND_TYPES = frozenset({"IN", "ADJ_IN", "CORR_IN", "TR_IN", "CC_IN", "REV_IN", "REV_TR_IN"})
    OUTBOUND_TYPES = frozenset({"OUT", "ADJ_OUT", "CORR_OUT", "TR_OUT", "CC_OUT", "COM", "REV_OUT", "REV_TR_OUT"})

    def __repr__(self):
        return f"<StockMovement {self.movement_type} item={self.item_id} qty={self.quantity}>"

    @property
    def signed_quantity(self) -> float:
        """أثر الحركة على الرصيد الفعلي: موجب للدخول، سالب للخروج، صفر للحجز وفكّه.

        الكمية تُخزَّن موجبة لكل الأنواع عدا COM وURS (سالبية تاريخيًا)، لذا
        يعتمد الأثر على نوع الحركة لا على إشارة الكمية المخزنة.
        """
        qty = abs(float(self.quantity or 0))
        if self.movement_type in self.INBOUND_TYPES:
            return qty
        if self.movement_type in self.OUTBOUND_TYPES:
            return -qty
        return 0.0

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
            "unit_cost": self.unit_cost or 0,
            "total_cost": self.total_cost or 0,
            "is_reversed": self.is_reversed,
            "reversed_at": self.reversed_at,
            "created_at": self.created_at,
        }