from datetime import datetime
from extensions import db

STATUS_DRAFT = "DRAFT"
STATUS_CONFIRMED = "CONFIRMED"
STATUS_DELIVERED = "DELIVERED"
STATUS_CANCELLED = "CANCELLED"


class SalesOrder(db.Model):
    __tablename__ = "sales_orders"

    id = db.Column(db.Integer, primary_key=True)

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

    status = db.Column(db.String(50), default=STATUS_DRAFT)

    order_date = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text)
    total_amount = db.Column(db.Float, default=0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # 🔥 العلاقة الصحيحة 100% بدون backref
    customer = db.relationship(
        "Customer",
        back_populates="orders",
        lazy=True
    )

    warehouse = db.relationship("Warehouse", backref="sales_orders")

    items = db.relationship(
        "SalesOrderItem",
        backref="sales_order",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<SalesOrder #{self.id} - {self.status}>"

    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "warehouse_id": self.warehouse_id,
            "status": self.status,
            "order_date": self.order_date,
            "notes": self.notes,
            "total_amount": self.total_amount,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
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

    quantity = db.Column(db.Float, nullable=False, default=1)
    unit_price = db.Column(db.Float, nullable=False, default=0)
    total_price = db.Column(db.Float, nullable=False, default=0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    item = db.relationship("Item")

    def __repr__(self):
        return f"<SOItem #{self.id} - SO {self.sales_order_id}>"

    def to_dict(self):
        return {
            "id": self.id,
            "sales_order_id": self.sales_order_id,
            "item_id": self.item_id,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "total_price": self.total_price,
            "created_at": self.created_at,
        }