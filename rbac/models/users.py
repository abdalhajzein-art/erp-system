from datetime import datetime
from extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import hashlib


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    # ------------------------------------------------------------
    # معلومات أساسية
    # ------------------------------------------------------------
    username = db.Column(db.String(80), unique=True, nullable=True, index=True)
    name = db.Column(db.String(120), nullable=True)

    # الإيميل (اختياري)
    email = db.Column(db.String(120), unique=True, nullable=True, index=True)

    # ------------------------------------------------------------
    # كلمة المرور
    # ------------------------------------------------------------
    password_hash = db.Column(db.String(255), nullable=False)
    password_fingerprint = db.Column(db.String(64), nullable=True, index=True)
    last_password_change = db.Column(db.DateTime, default=datetime.utcnow)

    # ------------------------------------------------------------
    # حالة الحساب
    # ------------------------------------------------------------
    is_active = db.Column(db.Boolean, default=True, index=True)
    is_suspended = db.Column(db.Boolean, default=False, index=True)
    suspended_at = db.Column(db.DateTime, nullable=True)
    suspended_reason = db.Column(db.String(255), nullable=True)

    # 🔥 مالك النظام
    is_owner = db.Column(db.Boolean, default=False, index=True)

    # ------------------------------------------------------------
    # محاولات تسجيل الدخول
    # ------------------------------------------------------------
    failed_attempts = db.Column(db.Integer, default=0)
    last_failed_at = db.Column(db.DateTime, nullable=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    suspended_until = db.Column(db.DateTime, nullable=True)
    totp_secret = db.Column(db.String(32), nullable=True)
    totp_enabled = db.Column(db.Boolean, default=False, nullable=False)

    # ------------------------------------------------------------
    # جلسات
    # ------------------------------------------------------------
    last_session_rotation = db.Column(db.DateTime, default=datetime.utcnow)
    force_logout_at = db.Column(db.DateTime, nullable=True)

    # ------------------------------------------------------------
    # SaaS Layer — Multi‑Tenant
    # ------------------------------------------------------------
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenants.id'), nullable=True, index=True)
    tenant = db.relationship("Tenant", backref="users", lazy="joined")

    # ------------------------------------------------------------
    # علاقة مع جدول user_roles (الجدول الوسيط)
    # ------------------------------------------------------------
    user_roles = db.relationship(
        "UserRole",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
        overlaps="roles,users"
    )

    # ------------------------------------------------------------
    # علاقة many-to-many مع Role
    # ------------------------------------------------------------
    roles = db.relationship(
        "Role",
        secondary="user_roles",
        back_populates="users",
        lazy="selectin",
        passive_deletes=True,
        overlaps="user_roles"
    )

    # ------------------------------------------------------------
    # Overrides (صلاحيات خاصة)
    # ------------------------------------------------------------
    permission_overrides = db.relationship(
        "UserPermissionOverride",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin"
    )

    # ------------------------------------------------------------
    # Password Helpers
    # ------------------------------------------------------------
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        self.last_password_change = datetime.utcnow()
        self.password_fingerprint = hashlib.sha256(password.encode()).hexdigest()

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    # ------------------------------------------------------------
    # Owner Helpers
    # ------------------------------------------------------------
    @property
    def is_system_owner(self) -> bool:
        """مالك المنصة (System Owner): علم is_owner=true ولا ينتمي لأي شركة.

        خاصية (property) وليست دالة: الوسطاء يقرؤونها بصيغة
        ``getattr(current_user, "is_system_owner", False)``. لو كانت دالة عادية
        لأعاد getattr كائن الدالة نفسه (قيمة truthy) فعُومِل كل مستخدم موثّق
        كمالك نظام وتعطّل عزل المستأجرين بالكامل (ثغرة PR #3).

        الشرطان معاً دفاع في العمق: ``is_owner`` حصري لمن ``tenant_id`` فارغ
        (يرمّمه ``_repair_company_owner_flags`` عند الإقلاع)، فحتى حالة بيانات
        غير صالحة (is_owner مع شركة) لا تمنح صلاحيات مالك المنصة.
        """
        return self.is_owner is True and self.tenant_id is None

    # ------------------------------------------------------------
    # Lockout Helpers
    # ------------------------------------------------------------
    def is_locked(self):
        return (
            self.suspended_until is not None
            and self.suspended_until > datetime.utcnow()
        )

    # ------------------------------------------------------------
    # Force Logout Helper
    # ------------------------------------------------------------
    def should_force_logout(self):
        return (
            self.force_logout_at is not None
            and self.force_logout_at <= datetime.utcnow()
        )

    # ------------------------------------------------------------
    # Role & Permission Helpers
    # ------------------------------------------------------------
    def has_role(self, role_name):
        return any(r.name == role_name for r in self.roles)

    def get_overrides(self):
        return self.permission_overrides

    # ------------------------------------------------------------
    # Permission Helper for Workflow Engine
    # ------------------------------------------------------------
    def can(self, permission_code):
        from rbac.middleware.access_control import has_permission
        return has_permission(self.id, permission_code)

    # ------------------------------------------------------------
    # تمثيل
    # ------------------------------------------------------------
    def __repr__(self):
        return f"<User {self.id} {self.username or self.email}>"


# ------------------------------------------------------------
# Flask-Login Loader
# ------------------------------------------------------------
from extensions import login_manager

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))