from extensions import db
from datetime import datetime, timedelta
import hashlib
import json


class Session(db.Model):
    __tablename__ = "sessions"

    id = db.Column(db.Integer, primary_key=True)

    # ------------------------------------------------------------
    # ربط بالمستخدم
    # ------------------------------------------------------------
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_sessions_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    user = db.relationship("User", lazy="selectin")

    # ------------------------------------------------------------
    # معلومات الجهاز والبيئة
    # ------------------------------------------------------------
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(255))
    device_token = db.Column(db.String(64), nullable=True, index=True)

    # بصمة الجلسة (IP + User-Agent + Device Token)
    session_fingerprint = db.Column(db.String(128), nullable=True, index=True)

    # نوع الجلسة (web / mobile / api / system)
    session_type = db.Column(db.String(20), default="web", index=True)

    # SaaS Layer
    tenant_id = db.Column(db.Integer, index=True)

    # ------------------------------------------------------------
    # أوقات الجلسة
    # ------------------------------------------------------------
    login_at = db.Column(db.DateTime, default=datetime.utcnow)
    logout_at = db.Column(db.DateTime, nullable=True)

    last_activity_at = db.Column(db.DateTime, default=datetime.utcnow)

    last_rotation_at = db.Column(db.DateTime, default=datetime.utcnow)

    expires_at = db.Column(
        db.DateTime,
        default=lambda: datetime.utcnow() + timedelta(days=7),
        index=True
    )

    # ------------------------------------------------------------
    # حالة الجلسة
    # ------------------------------------------------------------
    is_active = db.Column(db.Boolean, default=True, index=True)

    force_terminated = db.Column(db.Boolean, default=False, index=True)
    force_terminated_at = db.Column(db.DateTime, nullable=True)
    force_terminated_reason = db.Column(db.String(255), nullable=True)

    terminated_by = db.Column(db.String(50), nullable=True)

    # ------------------------------------------------------------
    # Security Flags
    # ------------------------------------------------------------
    suspicious_ip = db.Column(db.Boolean, default=False)
    suspicious_device = db.Column(db.Boolean, default=False)
    hijack_detected = db.Column(db.Boolean, default=False)
    rotation_required = db.Column(db.Boolean, default=False)

    # ------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------

    def compute_fingerprint(self):
        """إنشاء بصمة للجلسة: المتصفح + رمز الجهاز (بلا IP — انظر validate_security)."""
        raw = f"{self.user_agent}|{self.device_token}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def update_fingerprint(self):
        """تحديث بصمة الجلسة."""
        self.session_fingerprint = self.compute_fingerprint()

    def is_expired(self) -> bool:
        return bool(self.expires_at and self.expires_at < datetime.utcnow())

    def is_force_killed(self) -> bool:
        return self.force_terminated is True

    def is_valid(self) -> bool:
        """تحقق شامل لصلاحية الجلسة."""
        if not self.is_active:
            return False
        if self.is_expired():
            return False
        if self.is_force_killed():
            return False
        if self.hijack_detected:
            return False
        return True

    def refresh(self):
        """تحديث الجلسة عند كل طلب."""
        self.last_activity_at = datetime.utcnow()

        # إذا مر أكثر من 24 ساعة → نطلب rotation
        if datetime.utcnow() - self.last_rotation_at > timedelta(hours=24):
            self.rotation_required = True

    def rotate(self):
        """تدوير الجلسة (تحديث session_id)."""
        self.last_rotation_at = datetime.utcnow()
        self.rotation_required = False

    def validate_security(self, current_ip, current_agent, current_device_token):
        """
        تحقق أمني: بصمة الجلسة = المتصفح + رمز الجهاز.

        عنوان IP **لا** يدخل في البصمة بعد الآن: يتغيّر طبيعياً (شبكة محمولة، VPN،
        والتنقّل بين وكلاء المنصة خلف موزّع الحمل)، وإدخاله كان يسبب تسجيل خروج
        كاذب برسالة "Session Hijacking Detected" لأي مستخدم يفتح تبويباً جديداً
        أو يُعيد الاتصال. يتغيّر IP الآن حدثاً مسجّلاً منخفض الخطورة فقط.

        الجلسات القديمة (بصمة ثلاثية العناصر) تُقبل مرة واحدة للحفاظ على الاستمرارية.
        """
        base_fingerprint = hashlib.sha256(
            f"{current_agent}|{current_device_token}".encode()
        ).hexdigest()
        legacy_fingerprint = hashlib.sha256(
            f"{current_ip}|{current_agent}|{current_device_token}".encode()
        ).hexdigest()

        if self.session_fingerprint and self.session_fingerprint not in (base_fingerprint, legacy_fingerprint):
            self.hijack_detected = True
            self.force_terminated = True
            self.force_terminated_at = datetime.utcnow()
            self.force_terminated_reason = "Session Hijacking Detected"
            self.is_active = False
            return False

        # حدّث البصمة إلى الصيغة الجديدة إن كانت قديمة
        if self.session_fingerprint == legacy_fingerprint and self.session_fingerprint != base_fingerprint:
            self.session_fingerprint = base_fingerprint

        return True

    def mark_logout(self, by: str = "user"):
        if not self.logout_at:
            self.logout_at = datetime.utcnow()
        self.is_active = False
        self.terminated_by = by

    def mark_force_terminated(self, reason: str = None, by: str = "system"):
        self.force_terminated = True
        self.force_terminated_at = datetime.utcnow()
        self.is_active = False
        self.terminated_by = by

        if reason:
            self.force_terminated_reason = reason

        if not self.logout_at:
            self.logout_at = datetime.utcnow()

    def terminate_all_other_sessions(self):
        """إنهاء كل الجلسات الأخرى للمستخدم."""
        sessions = Session.query.filter(
            Session.user_id == self.user_id,
            Session.id != self.id,
            Session.is_active == True
        ).all()

        for s in sessions:
            s.mark_force_terminated(reason="Password Changed", by="system")

    # ------------------------------------------------------------
    # تمثيل
    # ------------------------------------------------------------

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "tenant_id": self.tenant_id,
            "device_token": self.device_token,
            "session_type": self.session_type,
            "login_at": self.login_at,
            "logout_at": self.logout_at,
            "last_activity_at": self.last_activity_at,
            "last_rotation_at": self.last_rotation_at,
            "expires_at": self.expires_at,
            "is_active": self.is_active,
            "force_terminated": self.force_terminated,
            "force_terminated_at": self.force_terminated_at,
            "force_terminated_reason": self.force_terminated_reason,
            "terminated_by": self.terminated_by,
            "suspicious_ip": self.suspicious_ip,
            "suspicious_device": self.suspicious_device,
            "hijack_detected": self.hijack_detected,
            "rotation_required": self.rotation_required,
        }

    def to_safe_dict(self):
        """نسخة آمنة للفرونت."""
        return {
            "id": self.id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "login_at": self.login_at,
            "is_active": self.is_active,
        }

    def to_admin_dict(self):
        """نسخة كاملة للوحة التحكم."""
        return self.to_dict()