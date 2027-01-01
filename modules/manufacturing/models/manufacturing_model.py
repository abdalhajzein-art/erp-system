from datetime import datetime

from extensions import db


class Bom(db.Model):
    __tablename__ = "manufacturing_boms"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, index=True)
    product_item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    quantity = db.Column(db.Float, nullable=False, default=1.0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class BomLine(db.Model):
    __tablename__ = "manufacturing_bom_lines"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, index=True)
    bom_id = db.Column(db.Integer, db.ForeignKey("manufacturing_boms.id", ondelete="CASCADE"), nullable=False, index=True)
    component_item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    quantity = db.Column(db.Float, nullable=False)
    scrap_percent = db.Column(db.Float, nullable=False, default=0.0)


class WorkOrder(db.Model):
    __tablename__ = "manufacturing_work_orders"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, index=True)
    bom_id = db.Column(db.Integer, db.ForeignKey("manufacturing_boms.id"), nullable=False)
    warehouse_id = db.Column(db.Integer, nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    reference = db.Column(db.String(40), nullable=False, unique=True, index=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
