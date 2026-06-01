from extensions import db
from datetime import datetime


class Permission(db.Model):
    __tablename__ = "permissions"

    id = db.Column(db.Integer, primary_key=True)

    # كود الصلاحية (مثل PRODUCT_VIEW)
    code = db.Column(db.String(255), unique=True, nullable=False, index=True)

    # اسم الصلاحية (مثل "View Products" أو "عرض المنتجات")
    name = db.Column(db.String(255), nullable=False)

    # وصف الصلاحية
    description = db.Column(db.String(255), nullable=True)

    # اسم عربي واضح (للمودال الجديد)
    arabic_name = db.Column(db.String(255), nullable=True)

    # تصنيف الصلاحية (group) مثل: USERS / ITEMS / SALES
    group = db.Column(db.String(120), nullable=True, index=True)

    # Metadata اختيارية
    intent = db.Column(db.String(120), nullable=True, index=True)
    impact = db.Column(db.String(50), default="IMPACT_LOW", index=True)
    sensitive = db.Column(db.Boolean, default=False, index=True)
    monitored = db.Column(db.Boolean, default=False, index=True)
    channel = db.Column(db.String(50), default="CHANNEL_SYSTEM", index=True)

    # تواريخ
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # علاقة مع جدول الربط RolePermission
    role_permissions = db.relationship(
        "RolePermission",
        back_populates="permission",
        cascade="all, delete-orphan",
        lazy="selectin"
    )

    def __repr__(self):
        return f"<Permission {self.code}>"

    # ============================================================
    #   Helper: get_or_create
    # ============================================================
    @staticmethod
    def get_or_create(code, name=None, description=None, arabic_name=None, group=None, **meta):
        """
        ينشئ الصلاحية إذا لم تكن موجودة.
        - يدعم الاسم العربي
        - يدعم التصنيف (group)
        - يحدّث البيانات لو تغيّرت في Permission Map
        """

        perm = Permission.query.filter_by(code=code).first()

        # ------------------------------------------------------------
        # موجود → نحدّثه لو في تغييرات
        # ------------------------------------------------------------
        if perm:
            changed = False

            if name and perm.name != name:
                perm.name = name
                changed = True

            if arabic_name and perm.arabic_name != arabic_name:
                perm.arabic_name = arabic_name
                changed = True

            if description and perm.description != description:
                perm.description = description
                changed = True

            if group and perm.group != group:
                perm.group = group
                changed = True

            # تحديث metadata
            for key, value in meta.items():
                if hasattr(perm, key) and getattr(perm, key) != value:
                    setattr(perm, key, value)
                    changed = True

            if changed:
                db.session.commit()

            return perm

        # ------------------------------------------------------------
        # غير موجود → ننشئه
        # ------------------------------------------------------------
        if not group:
            group = code.split("_")[0] if "_" in code else "GENERAL"

        perm = Permission(
            code=code,
            name=name or code.replace("_", " ").title(),
            description=description,
            arabic_name=arabic_name,
            group=group,
            **meta
        )

        db.session.add(perm)
        db.session.commit()
        return perm

    # ============================================================
    #   Sync from PermissionDefinition
    # ============================================================
    def sync_from_definition(self, definition):
        """
        تحديث الصلاحية بناءً على PermissionDefinition.
        """

        changed = False

        fields = [
            "arabic_name", "intent", "impact",
            "sensitive", "monitored", "channel", "module"
        ]

        for field in fields:
            new_value = getattr(definition, field, None)
            if hasattr(self, field) and getattr(self, field) != new_value:
                setattr(self, field, new_value)
                changed = True

        if changed:
            db.session.commit()

    # ============================================================
    #   Helpers للمودال الجديد
    # ============================================================
    def display_name(self):
        return self.arabic_name or self.name

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "arabic_name": self.arabic_name,
            "description": self.description,
            "group": self.group,
            "intent": self.intent,
            "impact": self.impact,
            "sensitive": self.sensitive,
            "monitored": self.monitored,
            "channel": self.channel,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_safe_dict(self):
        """نسخة خفيفة بدون metadata حساسة."""
        return {
            "id": self.id,
            "code": self.code,
            "name": self.display_name(),
            "group": self.group,
        }