from extensions import db
from datetime import datetime
from rbac.models.roles import Role
from rbac.models.users import User


class UserRole(db.Model):
    __tablename__ = "user_roles"

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )

    role_id = db.Column(
        db.Integer,
        db.ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    # ------------------------------------------------------------
    # علاقات
    # ------------------------------------------------------------
    user = db.relationship(
        "User",
        back_populates="user_roles",
        overlaps="roles,users"
    )

    role = db.relationship(
        "Role",
        back_populates="user_roles",
        overlaps="roles,users"
    )

    def __repr__(self):
        return f"<UserRole user={self.user_id} role={self.role_id}>"

    # ============================================================
    #   Helper Methods
    # ============================================================

    @staticmethod
    def assign(user, role):
        """
        تعيين دور لمستخدم.
        النسخة المحسّنة:
        - حماية دور المالك
        - منع تعدد الأدوار
        - منع منح Owner لغير المالك
        - منع خلط الأدوار بين الشركات
        """

        # 🔥 منع خلط الشركات
        if user.tenant_id != role.tenant_id:
            raise Exception("لا يمكن تعيين دور من شركة مختلفة")

        # حماية دور المالك
        if user.is_owner and role.name != Role.OWNER_ROLE_NAME:
            raise Exception("لا يمكن تغيير دور مالك النظام")

        if role.name == Role.OWNER_ROLE_NAME and not user.is_owner:
            raise Exception("لا يمكن منح دور مالك النظام لأي مستخدم")

        # منع تعدد الأدوار
        existing_roles = UserRole.query.filter_by(user_id=user.id).all()

        if existing_roles:
            # الدور موجود مسبقًا → تجاهل
            if any(ur.role_id == role.id for ur in existing_roles):
                return

            raise Exception("لا يمكن إعطاء أكثر من دور واحد للمستخدم")

        # إنشاء الربط
        ur = UserRole(user_id=user.id, role_id=role.id)
        db.session.add(ur)
        db.session.commit()
        return ur

    @staticmethod
    def remove(user, role):
        """
        إزالة دور من مستخدم.
        النسخة المحسّنة:
        - حماية دور المالك
        - منع إزالة آخر دور
        """

        # حماية دور المالك
        if role.name == Role.OWNER_ROLE_NAME:
            raise Exception("لا يمكن إزالة دور المالك")

        ur = UserRole.query.filter_by(
            user_id=user.id,
            role_id=role.id
        ).first()

        if not ur:
            return False

        # منع إزالة آخر دور
        count_roles = UserRole.query.filter_by(user_id=user.id).count()
        if count_roles <= 1:
            raise Exception("لا يمكن إزالة الدور الوحيد للمستخدم")

        db.session.delete(ur)
        db.session.commit()
        return True