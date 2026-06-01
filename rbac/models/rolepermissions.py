from extensions import db
from datetime import datetime


class RolePermission(db.Model):
    __tablename__ = "role_permissions"

    # ============================================================
    #   Columns
    # ============================================================
    role_id = db.Column(
        db.Integer,
        db.ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )

    permission_id = db.Column(
        db.Integer,
        db.ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    # ============================================================
    #   Relationships
    # ============================================================
    role = db.relationship("Role", back_populates="role_permissions")
    permission = db.relationship("Permission", back_populates="role_permissions")

    def __repr__(self):
        return f"<RolePermission role={self.role_id} perm={self.permission_id}>"

    # ============================================================
    #   Helper: Assign Permission to Role
    # ============================================================
    @staticmethod
    def assign(role, permission):
        """
        يربط دورًا بصلاحية معيّنة إذا لم تكن موجودة مسبقًا.
        النسخة المحسّنة:
        - منع التكرار
        - حماية من الصلاحيات الحساسة
        - دعم sync
        """

        # منع منح صلاحيات حساسة لأدوار غير موثوقة
        if getattr(permission, "sensitive", False) and role.name not in ("Owner", "Admin"):
            raise Exception(f"لا يمكن منح الصلاحية الحساسة: {permission.code}")

        exists = RolePermission.query.filter_by(
            role_id=role.id,
            permission_id=permission.id
        ).first()

        if exists:
            return exists

        rp = RolePermission(role_id=role.id, permission_id=permission.id)
        db.session.add(rp)
        db.session.commit()
        return rp

    # ============================================================
    #   Helper: Remove Permission from Role
    # ============================================================
    @staticmethod
    def remove(role, permission):
        """
        إزالة صلاحية من دور.
        النسخة المحسّنة:
        - حماية من حذف صلاحيات حساسة من أدوار أساسية
        """

        rp = RolePermission.query.filter_by(
            role_id=role.id,
            permission_id=permission.id
        ).first()

        if not rp:
            return False

        # منع إزالة صلاحيات حساسة من أدوار حرجة
        if getattr(permission, "sensitive", False) and role.name in ("Owner", "Admin"):
            raise Exception("لا يمكن إزالة صلاحية حساسة من دور أساسي")

        db.session.delete(rp)
        db.session.commit()
        return True

    # ============================================================
    #   Helper: Get Permission IDs for a Role
    # ============================================================
    @staticmethod
    def get_permissions_for_role(role_id):
        """
        يرجع قائمة IDs لصلاحيات الدور.
        مفيد جدًا للـ API والمودال الجديد.
        """
        rows = RolePermission.query.filter_by(role_id=role_id).all()
        return [r.permission_id for r in rows]