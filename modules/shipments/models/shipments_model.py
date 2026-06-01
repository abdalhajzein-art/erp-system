from datetime import datetime
from extensions import db


class ShipmentHeader(db.Model):
    __tablename__ = "shipment_headers"

    id = db.Column(db.Integer, primary_key=True)

    # -----------------------------------------
    # Relations
    # -----------------------------------------
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)

    customer  = db.relationship("Customer")
    warehouse = db.relationship("Warehouse")

    # 🔥 إضافة tenant_id هنا
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    # 🔥 ربط مع أمر البيع
    sales_order_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_orders.id", ondelete="SET NULL"),
        nullable=True
    )

    sales_order = db.relationship("SalesOrder", back_populates="shipments")

    # -----------------------------------------
    # Status
    # -----------------------------------------
    status = db.Column(db.String(20), default="draft", nullable=False)

    note = db.Column(db.String(500))

    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime, nullable=True)

    # -----------------------------------------
    # Relationship with lines
    # -----------------------------------------
    lines = db.relationship(
        "ShipmentLine",
        backref="header",
        cascade="all, delete-orphan",
        lazy=True
    )

    # -----------------------------------------
    # Helpers
    # -----------------------------------------
    @property
    def is_draft(self):
        return self.status == "draft"

    @property
    def is_confirmed(self):
        return self.status == "confirmed"

    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "warehouse_id": self.warehouse_id,
            "tenant_id": self.tenant_id,   # ← مهم
            "sales_order_id": self.sales_order_id,
            "status": self.status,
            "note": self.note,
            "created_at": self.created_at,
            "confirmed_at": self.confirmed_at,
            "lines": [line.to_dict() for line in self.lines],
        }


class ShipmentLine(db.Model):
    __tablename__ = "shipment_lines"

    id = db.Column(db.Integer, primary_key=True)

    header_id = db.Column(db.Integer, db.ForeignKey("shipment_headers.id"), nullable=False)

    # -----------------------------------------
    # Item
    # -----------------------------------------
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    item = db.relationship("Item")

    quantity = db.Column(db.Float, nullable=False)

    unit = db.Column(db.String(20), nullable=True)
    unit_price = db.Column(db.Float, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 🔥 ربط مع سطر أمر البيع
    sales_order_item_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_order_items.id", ondelete="SET NULL"),
        nullable=True
    )

    sales_order_item = db.relationship("SalesOrderItem", back_populates="shipment_lines")

    def to_dict(self):
        return {
            "id": self.id,
            "header_id": self.header_id,
            "item_id": self.item_id,
            "quantity": self.quantity,
            "unit": self.unit,
            "unit_price": self.unit_price,
            "created_at": self.created_at,
            "sales_order_item_id": self.sales_order_item_id,
        }