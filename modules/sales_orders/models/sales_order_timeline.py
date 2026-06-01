from datetime import datetime
from extensions import db


class SalesOrderTimeline(db.Model):
    __tablename__ = "sales_order_timeline"

    id = db.Column(db.Integer, primary_key=True)

    # 🔥 Multi‑Tenant
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    # الربط مع أمر البيع
    sales_order_id = db.Column(
        db.Integer,
        db.ForeignKey("sales_orders.id", ondelete="CASCADE"),
        nullable=False
    )

    # نوع الحدث (submitted, step_approved, order_approved, rejected...)
    action = db.Column(db.String(255), nullable=False)

    # ملاحظات إضافية
    note = db.Column(db.Text)

    # المستخدم (نص اختياري)
    user = db.Column(db.String(100))

    # ✨ المستخدم الحقيقي (ID) — مهم لسلسلة الاعتماد
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    # ✨ الحالة قبل وبعد — مهم للتتبع
    before_status = db.Column(db.String(50))
    after_status = db.Column(db.String(50))

    # معلومات الجهاز
    ip = db.Column(db.String(50))
    device = db.Column(db.String(255))

    # Tags اختيارية
    tags = db.Column(db.String(255))

    # وقت الإنشاء
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<SOTimeline #{self.id} - SO {self.sales_order_id}>"

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "sales_order_id": self.sales_order_id,
            "action": self.action,
            "note": self.note,
            "user": self.user,
            "user_id": self.user_id,
            "before_status": self.before_status,
            "after_status": self.after_status,
            "ip": self.ip,
            "device": self.device,
            "tags": self.tags,
            "created_at": self.created_at,
        }

    # ------------------------------------------------------------
    # Helper: Add Timeline Event
    # ------------------------------------------------------------
    @staticmethod
    def add_event(order_id, action, note="", user=None, user_id=None,
                  before_status=None, after_status=None,
                  ip=None, device=None, tags=None, tenant_id=None):

        entry = SalesOrderTimeline(
            tenant_id=tenant_id,
            sales_order_id=order_id,
            action=action,
            note=note,
            user=user,
            user_id=user_id,
            before_status=before_status,
            after_status=after_status,
            ip=ip,
            device=device,
            tags=tags,
        )

        db.session.add(entry)
        db.session.commit()
        return entry