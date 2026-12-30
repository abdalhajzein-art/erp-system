from extensions import db
from datetime import datetime


class Role(db.Model):
    __tablename__ = "roles"

    OWNER_ROLE_NAME = "Owner"

    id = db.Column(db.Integer, primary_key=True)

    # اسم الدور — لم يعد unique
    name = db.Column(db.String(120), nullable=False, index=True)

    # وصف اختياري
    description = db.Column(db.String(255), nullable=True)

    # 🔥 ربط الدور بالشركة (Tenant)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ============================================================
    # علاقات
    # ============================================================

    # علاقة مع جدول user_roles
    user_roles = db.relationship(
        "UserRole",
        back_populates="role",
        cascade="all, delete-orphan",
        lazy="selectin",
        overlaps="roles,users"
    )

    # علاقة many-to-many مع User
    users = db.relationship(
        "User",
        secondary="user_roles",
        back_populates="roles",
        lazy="selectin",
        passive_deletes=True,
        overlaps="user_roles"
    )

    # علاقة مع جدول RolePermission
    role_permissions = db.relationship(
        "RolePermission",
        back_populates="role",
        cascade="all, delete-orphan",
        lazy="dynamic"
    )

    # ============================================================
    # Helpers
    # ============================================================

    def __repr__(self):
        return f"<Role {self.id} {self.name} (tenant={self.tenant_id})>"

    def is_owner_role(self):
        return self.name == self.OWNER_ROLE_NAME

    def add_permission(self, permission):
        from rbac.models.rolepermissions import RolePermission

        if getattr(permission, "sensitive", False) and not self.is_owner_role():
            raise Exception(f"لا يمكن منح الصلاحية الحساسة: {permission.code}")

        exists = RolePermission.query.filter_by(
            role_id=self.id,
            permission_id=permission.id
        ).first()

        if exists:
            return exists

        rp = RolePermission(role_id=self.id, permission_id=permission.id)
        db.session.add(rp)
        db.session.commit()
        return rp

    def remove_permission(self, permission):
        from rbac.models.rolepermissions import RolePermission

        rp = RolePermission.query.filter_by(
            role_id=self.id,
            permission_id=permission.id
        ).first()

        if not rp:
            return False

        if getattr(permission, "sensitive", False) and self.name in ("Owner", "Admin"):
            raise Exception("لا يمكن إزالة صلاحية حساسة من دور أساسي")

        db.session.delete(rp)
        db.session.commit()
        return True

    def has_permission(self, code):
        return any(rp.permission.code == code for rp in self.role_permissions)

    def permission_codes(self):
        return [rp.permission.code for rp in self.role_permissions.all()]

    def permission_ids(self):
        return [rp.permission_id for rp in self.role_permissions.all()]

    def permissions_grouped(self):
        grouped = {}
        for rp in self.role_permissions.all():
            group = rp.permission.group or "GENERAL"
            grouped.setdefault(group, []).append(rp.permission)
        return grouped

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "tenant_id": self.tenant_id,
            "description": self.description,
            "permissions": self.permission_codes(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }