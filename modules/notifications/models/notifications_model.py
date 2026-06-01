from datetime import datetime
from extensions import db


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)

    # لمن هذا الإشعار؟
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True, nullable=False)
    user = db.relationship("User", backref="notifications")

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