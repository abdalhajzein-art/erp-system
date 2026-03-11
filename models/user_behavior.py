from extensions import db
from datetime import datetime
from sqlalchemy.dialects.postgresql import JSON


class UserBehavior(db.Model):
    __tablename__ = "user_behavior"

    id = db.Column(db.Integer, primary_key=True)

    # FK
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_behavior_user_id"),
        nullable=False
    )
    user = db.relationship("User")

    # الصلاحية
    permission_code = db.Column(db.String(100), nullable=False)

    # نية العملية
    intent = db.Column(db.String(200), nullable=True)

    # مستوى الأثر
    impact = db.Column(db.String(200), nullable=True)

    # القناة (web / api / mobile / system)
    channel = db.Column(db.String(200), nullable=True)

    # هل العملية حساسة؟
    is_sensitive = db.Column(db.Boolean, default=False)

    # هل العملية مراقبة؟
    is_monitored = db.Column(db.Boolean, default=False)

    # هل العملية مسموحة؟
    is_allowed = db.Column(db.Boolean, default=True)

    # ============================
    #   بيانات تقنية إضافية
    # ============================

    endpoint = db.Column(db.String(300), nullable=True)
    method = db.Column(db.String(20), nullable=True)

    ip = db.Column(db.String(100), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)

    # نوع الجهاز (mobile / desktop / tablet)
    device_type = db.Column(db.String(50), nullable=True)

    # الموقع الجغرافي (اختياري)
    geo_location = db.Column(db.String(200), nullable=True)

    # بيانات خام (before/after/payload)
    raw_data = db.Column(JSON, nullable=True)

    # ============================
    #   التواريخ
    # ============================

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )