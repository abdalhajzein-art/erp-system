import os
from datetime import datetime
from extensions import db

# الحالات الأساسية لأمر البيع
STATUS_DRAFT     = "draft"
STATUS_APPROVED  = "approved"
STATUS_PARTIAL   = "partial"
STATUS_SHIPPED   = "shipped"
STATUS_CANCELLED = "cancelled"


class SalesOrder(db.Model):
    __tablename__ = "sales_orders"

    id = db.Column(db.Integer, primary_key=True)

    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False
    )

    warehouse_id = db.Column(
        db.Integer,
        db.ForeignKey("warehouses.id"),
        nullable=False
    )

    # 🔥 من أنشأ الطلب
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    status = db.Column(db.String(50), default=STATUS_DRAFT)

    status_sub = db.Column(db.String(50), nullable=True)
    approval_status = db.Column(db.String(50), nullable=True)

    submitted_at = db.Column(db.DateTime, nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    rejected_at = db.Column(db.DateTime, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    reopened_at = db.Column(db.DateTime, nullable=True)

    rejected_by_id = db.Column(db.Integer, nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)
    close_reason = db.Column(db.Text, nullable=True)

    order_date   = db.Column(db.DateTime, default=datetime.utcnow)
    notes        = db.Column(db.Text)
    total_amount = db.Column(db.Float, default=0.0)
    
    operational_data = db.Column(db.JSON, default={})

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # ============================================================
    # العلاقات
    # ============================================================

    created_by = db.relationship(
        "User",
        foreign_keys=[created_by_id],
        lazy="joined"
    )

    customer = db.relationship(
        "Customer",
        back_populates="orders",
        lazy="joined"
    )

    warehouse = db.relationship(
        "Warehouse",
        backref="sales_orders",
        lazy="joined"
    )

    items = db.relationship(
        "SalesOrderItem",
        backref="sales_order",
        lazy="select",
        cascade="all, delete-orphan"
    )

    timeline = db.relationship(
        "SalesOrderTimeline",
        backref="order",
        lazy="select",
        cascade="all, delete-orphan"
    )

    shipments = db.relationship(
        "ShipmentHeader",
        back_populates="sales_order",
        lazy="select"
    )

    # ============================================================
    # Properties
    # ============================================================

    @property
    def shipped_sum(self):
        if not self.items:
            return 0.0
        return sum((i.shipped_qty or 0.0) for i in self.items)

    @property
    def ordered_sum(self):
        if not self.items:
            return 0.0
        return sum((i.quantity or 0.0) for i in self.items)

    @property
    def remaining_to_ship(self):
        return max(0.0, self.ordered_sum - self.shipped_sum)

    def __repr__(self):
        return f"<SalesOrder #{self.id} - {self.status}>"

    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else "N/A",
            "warehouse_id": self.warehouse_id,
            "status": self.status,
            "status_sub": self.status_sub,
            "approval_status": self.approval_status,
            "order_date": self.order_date.isoformat() if self.order_date else None,
            "total_amount": self.total_amount,
            "shipped_sum": self.shipped_sum,
            "remaining_to_ship": self.remaining_to_ship
        }


class SalesOrderItem(db.Model):
    __tablename__ = "sales_order_items"

    id = db.Column(db.Integer, primary_key=True)

    sales_order_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_orders.id", ondelete="CASCADE"),
        nullable=False
    )

    item_id = db.Column(
        db.Integer,
        db.ForeignKey("items.id"),
        nullable=False
    )

    quantity    = db.Column(db.Float, nullable=False, default=1.0)
    unit_price  = db.Column(db.Float, nullable=False, default=0.0)
    total_price = db.Column(db.Float, nullable=False, default=0.0)

    shipped_qty = db.Column(db.Float, default=0.0)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    item = db.relationship("Item", lazy="joined")

    shipment_lines = db.relationship(
        "ShipmentLine",
        back_populates="sales_order_item",
        lazy="select"
    )

    @property
    def remaining_qty(self):
        return max(0.0, (self.quantity or 0.0) - (self.shipped_qty or 0.0))

    def __repr__(self):
        return f"<SOItem #{self.id} - SO {self.sales_order_id}>"

    def to_dict(self):
        return {
            "id": self.id,
            "sales_order_id": self.sales_order_id,
            "item_id": self.item_id,
            "item_name": self.item.name if self.item else "N/A",
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "total_price": self.total_price,
            "shipped_qty": self.shipped_qty,
            "remaining_qty": self.remaining_qty,
        }