from extensions import db
from datetime import datetime
from rbac.models.permissions import Permission


class UserPermissionOverride(db.Model):
    __tablename__ = "user_permission_overrides"

    # ------------------------------------------------------------
    # المفاتيح الأساسية
    # ------------------------------------------------------------
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )

    permission_id = db.Column(
        db.Integer,
        db.ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )

    # allow = True  → أضف صلاحية فوق صلاحيات الدور
    # allow = False → احذف صلاحية من صلاحيات الدور
    allow = db.Column(db.Boolean, nullable=False)

    # ------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, nullable=True)  # admin_id أو system

    # ------------------------------------------------------------
    # علاقات ORM
    # ------------------------------------------------------------
    user = db.relationship("User", back_populates="permission_overrides")
    permission = db.relationship("Permission")

    def __repr__(self):
        return f"<Override user={self.user_id} perm={self.permission_id} allow={self.allow}>"

    # ============================================================
    #   Helpers
    # ============================================================

    @staticmethod
    def set_override(user_id, permission_id, allow, created_by=None):
        """
        ينشئ أو يحدّث override لمستخدم معيّن.
        النسخة المحسّنة:
        - منع التكرار
        - تحديث allow بدل إنشاء سجل جديد
        - منع تعديل صلاحيات حساسة
        - منع override عديم الفائدة
        - دعم future-proofing
        """

        perm = Permission.query.get(permission_id)
        if not perm:
            raise Exception("الصلاحية غير موجودة")

        # ------------------------------------------------------------
        # منع العبث بالصلاحيات الحساسة
        # ------------------------------------------------------------
        if perm.sensitive:
            raise Exception("لا يمكن تعديل صلاحية حساسة عبر override")

        # ------------------------------------------------------------
        # منع override عديم الفائدة
        # مثال: allow=True بينما الدور يمتلك الصلاحية بالفعل
        # ------------------------------------------------------------
        from rbac.models.userroles import UserRole
        from rbac.models.rolepermissions import RolePermission

        # هل المستخدم يمتلك الدور؟
        role_ids = [ur.role_id for ur in UserRole.query.filter_by(user_id=user_id).all()]
        role_perms = {
            rp.permission_id
            for rp in RolePermission.query.filter(RolePermission.role_id.in_(role_ids)).all()
        }

        if allow is True and permission_id in role_perms:
            # لا داعي لعمل override لأن الدور يمتلك الصلاحية
            return None

        if allow is False and permission_id not in role_perms:
            # لا داعي لعمل override لأن الدور لا يمتلك الصلاحية أصلاً
            return None

        # ------------------------------------------------------------
        # تحديث أو إنشاء override
        # ------------------------------------------------------------
        existing = UserPermissionOverride.query.filter_by(
            user_id=user_id,
            permission_id=permission_id
        ).first()

        if existing:
            existing.allow = allow
            existing.created_by = created_by
            db.session.commit()
            return existing

        override = UserPermissionOverride(
            user_id=user_id,
            permission_id=permission_id,
            allow=allow,
            created_by=created_by
        )
        db.session.add(override)
        db.session.commit()
        return override

    @staticmethod
    def remove_override(user_id, permission_id):
        """
        يحذف override معيّن.
        """

        existing = UserPermissionOverride.query.filter_by(
            user_id=user_id,
            permission_id=permission_id
        ).first()

        if existing:
            db.session.delete(existing)
            db.session.commit()
            return True

        return False

    @staticmethod
    def get_overrides_for_user(user_id):
        """
        يرجع قائمة overrides للمستخدم.
        """
        return UserPermissionOverride.query.filter_by(user_id=user_id).all()

    @staticmethod
    def get_override_codes(user_id):
        """
        يرجع dict بالشكل:
        { "PRODUCT_VIEW": True, "SALES_DELETE": False }
        """
        rows = UserPermissionOverride.query.filter_by(user_id=user_id).all()
        return {row.permission.code: row.allow for row in rows}