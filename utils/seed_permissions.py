from extensions import db
from app import create_app

from models.permissions import Permission
from models.roles import Role
from models.userroles import UserRole
from models.rolepermissions import RolePermission

# نستورد كل الصلاحيات من permission_map
from utils.permission_map import (
    ITEMS_PERMISSIONS,
    CUSTOMERS_PERMISSIONS,
    SUPPLIERS_PERMISSIONS,
    INVENTORY_PERMISSIONS,
    STOCK_PERMISSIONS,
    WAREHOUSES_PERMISSIONS,
    PURCHASE_ORDERS_PERMISSIONS,
    SALES_ORDERS_PERMISSIONS,
    SALES_PERMISSIONS,
    FILES_PERMISSIONS,
    NOTIFICATIONS_PERMISSIONS,
    ROLE_PERMISSIONS,
    PERMISSION_PERMISSIONS,
    ROLEPERMISSIONS_PERMISSIONS,
    USERROLES_PERMISSIONS,
    USER_PERMISSIONS,
    SETTINGS_PERMISSIONS,
    LOGS_PERMISSIONS,
)

# نجمع كل الصلاحيات في قائمة واحدة
ALL_PERMISSION_GROUPS = (
    ITEMS_PERMISSIONS
    + CUSTOMERS_PERMISSIONS
    + SUPPLIERS_PERMISSIONS
    + INVENTORY_PERMISSIONS
    + STOCK_PERMISSIONS
    + WAREHOUSES_PERMISSIONS
    + PURCHASE_ORDERS_PERMISSIONS
    + SALES_ORDERS_PERMISSIONS
    + SALES_PERMISSIONS
    + FILES_PERMISSIONS
    + NOTIFICATIONS_PERMISSIONS
    + ROLE_PERMISSIONS
    + PERMISSION_PERMISSIONS
    + ROLEPERMISSIONS_PERMISSIONS
    + USERROLES_PERMISSIONS
    + USER_PERMISSIONS
    + SETTINGS_PERMISSIONS
    + LOGS_PERMISSIONS
)

def seed_permissions(superadmin_user_id=7):
    app = create_app()

    with app.app_context():
        print("🔧 بدء تهيئة نظام الصلاحيات...")

        # 1) إنشاء الصلاحيات
        created = 0
        for perm_def in ALL_PERMISSION_GROUPS:
            exists = Permission.query.filter_by(code=perm_def.code).first()
            if not exists:
                perm = Permission(code=perm_def.code, description=perm_def.code.replace("_", " ").title())
                db.session.add(perm)
                created += 1

        db.session.commit()
        print(f"✅ تم إنشاء {created} صلاحية جديدة.")

        # 2) إنشاء دور SuperAdmin
        super_role = Role.query.filter_by(name="SuperAdmin").first()
        if not super_role:
            super_role = Role(name="SuperAdmin")
            db.session.add(super_role)
            db.session.commit()
            print("🛡️ تم إنشاء دور SuperAdmin.")

        # 3) ربط SuperAdmin بكل الصلاحيات
        all_perms = Permission.query.all()
        linked = 0
        for p in all_perms:
            exists = RolePermission.query.filter_by(role_id=super_role.id, permission_id=p.id).first()
            if not exists:
                db.session.add(RolePermission(role_id=super_role.id, permission_id=p.id))
                linked += 1

        db.session.commit()
        print(f"🔗 تم ربط {linked} صلاحية بدور SuperAdmin.")

        # 4) ربط المستخدم بدور SuperAdmin
        exists = UserRole.query.filter_by(user_id=superadmin_user_id, role_id=super_role.id).first()
        if not exists:
            db.session.add(UserRole(user_id=superadmin_user_id, role_id=super_role.id))
            db.session.commit()
            print(f"👑 تم إعطاء المستخدم {superadmin_user_id} دور SuperAdmin.")

        print("🎉 تهيئة نظام الصلاحيات اكتملت بنجاح!")


if __name__ == "__main__":
    seed_permissions()