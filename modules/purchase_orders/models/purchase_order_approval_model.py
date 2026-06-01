from extensions import db
from datetime import datetime


class PurchaseOrderApproval(db.Model):
    __tablename__ = "purchase_order_approvals"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    # الربط مع أمر الشراء
    purchase_order_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_orders.id"),
        nullable=False
    )

    # رقم المرحلة (1، 2، 3...)
    step_number = db.Column(db.Integer, nullable=False)

    # الدور المطلوب لاعتماد هذه المرحلة
    role_required = db.Column(db.String(100), nullable=False)

    # المستخدم الذي قام بالاعتماد (إن وجد)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    approved_at = db.Column(db.DateTime)

    # حالة المرحلة: pending / approved / rejected
    status = db.Column(db.String(20), default="pending")

    # تعليق اختياري
    comment = db.Column(db.Text)

    # هل تم تجاوز هذه المرحلة (في حالة override)
    skipped = db.Column(db.Boolean, default=False)

    # وقت الإنشاء
    created_at = db.Column(db.DateTime, default=datetime.utcnow)