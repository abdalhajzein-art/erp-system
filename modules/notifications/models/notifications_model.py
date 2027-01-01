from datetime import datetime
from extensions import db
from sqlalchemy import event, select


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)

    # لمن هذا الإشعار؟
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True, nullable=False)
    user = db.relationship("User", backref="notifications")

    # ------------------------------------------------------------
    #   SaaS — نطاق المستأجر (يخضع لفلتر العزل العام في app.py).
    #   يُشتق من المستلم تلقائياً عند الإدراج (أنظر الحدث أسفل النموذج).
    # ------------------------------------------------------------
    tenant_id = db.Column(db.Integer, index=True)

    # المحتوى
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(50), default="info")  # info / success / warning / error

    # حالة القراءة
    is_read = db.Column(db.Boolean, default=False, index=True)

    # ربط الإشعار بحدث داخل النظام
    link = db.Column(db.String(255), nullable=True)

    # 🔥 رقم الكيان المرتبط (مثل رقم أمر الشراء)
    object_id = db.Column(db.Integer, nullable=True)

    # تصنيف وأولوية
    category = db.Column(db.String(50), nullable=True, index=True)   # purchase / inventory / system ...
    priority = db.Column(db.String(20), default="normal")            # low / normal / high

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "message": self.message,
            "type": self.type,
            "is_read": self.is_read,
            "link": self.link,
            "object_id": self.object_id,   # ← تمت إضافتها
            "category": self.category,
            "priority": self.priority,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Notification {self.id} user={self.user_id} {self.title}>"


# ============================================================
#   اشتقاق المستأجر عند الإدراج — يعمل في أي سياق
#   (طلب عادي، منطقة مالك النظام، مهام خلفية): خطاف before_flush في app.py
#   يملأ tenant_id داخل طلب المستأجر فقط، فأُضيف هذا الاشتقاق من المستلم
#   حتى لا يبقى إشعار بلا مستأجر (فتخفيه فلتر العزل عن صاحبه).
# ============================================================
@event.listens_for(Notification, "before_insert")
def _derive_notification_tenant(mapper, connection, target):
    if target.tenant_id is None and target.user_id is not None:
        from rbac.models.users import User

        target.tenant_id = connection.execute(
            select(User.__table__.c.tenant_id).where(User.__table__.c.id == target.user_id)
        ).scalar()