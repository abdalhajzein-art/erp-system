from extensions import db
from models.roles import Role
from models.permissions import Permission
from models.rolepermissions import RolePermission
from models.userroles import UserRole

from utils.permission_map import (
    PRODUCT_PERMISSIONS,
    CUSTOMER_PERMISSIONS,
    SUPPLIER_PERMISSIONS,
    INVENTORY_PERMISSIONS,
    ROLE_PERMISSIONS,
    PERMISSION_PERMISSIONS,
    ROLEPERMISSIONS_PERMISSIONS,
    USERROLES_PERMISSIONS,
    USER_PERMISSIONS,
    SETTINGS_PERMISSIONS,
    LOGS_PERMISSIONS,
)

ALL_PERMISSION_GROUPS = (
    PRODUCT_PERMISSIONS
    + CUSTOMER_PERMISSIONS
    + SUPPLIER_PERMISSIONS
    + INVENTORY_PERMISSIONS
    + ROLE_PERMISSIONS
    + PERMISSION_PERMISSIONS
    + ROLEPERMISSIONS_PERMISSIONS
    + USERROLES_PERMISSIONS
    + USER_PERMISSIONS
    + SETTINGS_PERMISSIONS
    + LOGS_PERMISSIONS
)


def auto_seed(user_id=None):
    """
    يقوم بإنشاء:
    - دور admin
    - كل الصلاحيات
    - ربط admin بكل الصلاحيات
    - ربط المستخدم الحالي بدور admin
    """

    print("🔥 Auto-Seed: Running...")

    # 1) إنشاء دور admin إذا غير موجود
    admin_role = Role.query.filter_by(name="admin").first()
    if not admin_role:
        admin_role = Role(name="admin", description="System Administrator")
        db.session.add(admin_role)
        db.session.commit()
        print("🔥 Auto-Seed: Created admin role")

    # 2) إنشاء الصلاحيات من PermissionDefinition
    for perm_def in ALL_PERMISSION_GROUPS:
        existing = Permission.query.filter_by(code=perm_def.code).first()
        if not existing:
            new_perm = Permission(
                code=perm_def.code,
                description=getattr(perm_def, "description", None)
            )
            db.session.add(new_perm)
            db.session.commit()
            print(f"🔥 Auto-Seed: Added permission {perm_def.code}")

    # 3) ربط admin بكل الصلاحيات
    all_permissions = Permission.query.all()
    for perm in all_permissions:
        exists = RolePermission.query.filter_by(
            role_id=admin_role.id,
            permission_id=perm.id
        ).first()

        if not exists:
            rp = RolePermission(role_id=admin_role.id, permission_id=perm.id)
            db.session.add(rp)
            db.session.commit()

    print("🔥 Auto-Seed: Admin now has ALL permissions")

    # 4) ربط المستخدم الحالي بدور admin
    if user_id:
        exists = UserRole.query.filter_by(
            user_id=user_id,
            role_id=admin_role.id
        ).first()

        if not exists:
            ur = UserRole(user_id=user_id, role_id=admin_role.id)
            db.session.add(ur)
            db.session.commit()
            print(f"🔥 Auto-Seed: User {user_id} linked to admin role")

    print("🔥 Auto-Seed: Completed")