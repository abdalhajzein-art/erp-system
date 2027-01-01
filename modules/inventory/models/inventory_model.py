from extensions import db
from datetime import datetime


class InventoryItem(db.Model):
    __tablename__ = "inventory"

    __table_args__ = (
        db.Index(
            "ix_inventory_item_wh_tenant",
            "item_id",
            "warehouse_id",
            "tenant_id"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=True)

    item = db.relationship("Item")
    warehouse = db.relationship("Warehouse")

    # الكميات الأساسية
    on_hand = db.Column(db.Float, default=0)          # الرصيد الفعلي
    reserved = db.Column(db.Float, default=0)         # الكمية المحجوزة
    incoming = db.Column(db.Float, default=0)
    min_quantity = db.Column(db.Float, default=0)

    # ---------------------------------------------------------
    # التكلفة (المرحلة 4) — المتوسط المتحرك للوحدة. مصدر واحد للمعادلات:
    # modules/inventory/services/inventory_engine/costing.py. تُحدَّث مع كل
    # حركة مخزنية (دخول بتكلفة / خروج بالمتوسط) وتُقارَن بدفتر الحركات
    # بمدقّق يكشف أي تباين. قيمة الرصيد = on_hand × avg_unit_cost (محسوبة،
    # لا تُخزَّن) حتى لا تنفصل عن الكمية.
    # ---------------------------------------------------------
    avg_unit_cost = db.Column(db.Float, default=0)

    # المخصص للشحن = نفس المحجوز، وينقص مع الشحن
    allocated_for_shipping = db.Column(db.Float, default=0)

    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # ---------------------------------------------------------
    # Properties
    # ---------------------------------------------------------
    @property
    def available(self) -> float:
        """المتاح للحجز = الرصيد الفعلي - المحجوز"""
        return (self.on_hand or 0) - (self.reserved or 0)

    @property
    def available_to_reserve(self) -> float:
        return self.available

    @property
    def stock_value(self) -> float:
        """قيمة الرصيد الدفترية بالتكلفة (المتوسط المتحرك) لا بسعر البيع."""
        return round((self.on_hand or 0) * (self.avg_unit_cost or 0), 2)

    # ---------------------------------------------------------
    # JSON Output
    # ---------------------------------------------------------
    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "warehouse_id": self.warehouse_id,
            "on_hand": self.on_hand,
            "reserved": self.reserved,
            "incoming": self.incoming,
            "min_quantity": self.min_quantity,
            "allocated_for_shipping": self.allocated_for_shipping,
            "avg_unit_cost": self.avg_unit_cost or 0,
            "stock_value": self.stock_value,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "available": self.available,
            "available_to_reserve": self.available_to_reserve,
        }

    # ---------------------------------------------------------
    # زيادة المخزون (IN)
    # ---------------------------------------------------------
    def apply_in(self, qty, ref_type=None, ref_id=None):
        if qty <= 0:
            raise ValueError("الكمية يجب أن تكون موجبة في apply_in.")
        self.on_hand = (self.on_hand or 0) + qty

    # ---------------------------------------------------------
    # تخفيض المخزون (OUT) — الشحن
    # ---------------------------------------------------------
    def apply_out(self, qty, ref_type=None, ref_id=None):
        if qty <= 0:
            raise ValueError("الكمية يجب أن تكون موجبة في apply_out.")

        # الشحن لا ينقص الرصيد الفعلي لأنو نزل عند الاعتماد
        # reserved و allocated_for_shipping ينقصوا فقط

        if (self.reserved or 0) < qty:
            raise ValueError("لا يمكن شحن أكثر من المحجوز.")

        self.reserved -= qty

        if (self.allocated_for_shipping or 0) >= qty:
            self.allocated_for_shipping -= qty
        else:
            self.allocated_for_shipping = 0

    # ---------------------------------------------------------
    # حجز كمية (Reservation)
    # ---------------------------------------------------------
    def apply_reserve(self, qty):
        if qty <= 0:
            raise ValueError("الكمية يجب أن تكون موجبة في apply_reserve.")
        if (self.on_hand or 0) < qty:
            raise ValueError("لا يمكن حجز كمية أكبر من الرصيد الفعلي.")

        # الحجز ينقص الرصيد الفعلي حسب منطقك
        self.on_hand -= qty

        # زيادة المحجوز
        self.reserved = (self.reserved or 0) + qty

        # المخصص للشحن = نفس المحجوز
        self.allocated_for_shipping = (self.allocated_for_shipping or 0) + qty

    # ---------------------------------------------------------
    # تحرير الحجز (Release)
    # ---------------------------------------------------------
    def apply_release(self, qty):
        if qty <= 0:
            raise ValueError("الكمية يجب أن تكون موجبة في apply_release.")
        if (self.reserved or 0) < qty:
            raise ValueError("لا يمكن تحرير أكثر من المحجوز.")

        self.reserved -= qty

        if (self.allocated_for_shipping or 0) >= qty:
            self.allocated_for_shipping -= qty
        else:
            self.allocated_for_shipping = 0

    # ---------------------------------------------------------
    # إضافة وارد (Incoming)
    # ---------------------------------------------------------
    def apply_incoming(self, qty):
        if qty <= 0:
            raise ValueError("الكمية يجب أن تكون موجبة في apply_incoming.")
        self.incoming = (self.incoming or 0) + qty

    # ---------------------------------------------------------
    # تصفير الوارد بعد الاستلام
    # ---------------------------------------------------------
    def clear_incoming(self, qty):
        if qty <= 0:
            raise ValueError("الكمية يجب أن تكون موجبة في clear_incoming.")
        if (self.incoming or 0) < qty:
            raise ValueError("لا يمكن تصفير وارد أكثر من المسجل.")
        self.incoming -= qty