

import sys as _sys
import os as _os
# تمكين التشغيل من داخل مجلد scripts/ أو tools/ (الجذر هو أب المجلد الحالي)
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

from rbac.models.roles import Role
from rbac.models.rolepermissions import RolePermission
from rbac.models.permissions import Permission
from extensions import db

def reset_role_permissions(role_name, tenant_id, new_permissions):
    role = Role.query.filter_by(name=role_name, tenant_id=tenant_id).first()
    if not role:
        print(f"❌ Role not found: {role_name}")
        return

    # 1) حذف كل الصلاحيات الحالية
    RolePermission.query.filter_by(role_id=role.id).delete()
    db.session.commit()

    # 2) إضافة الصلاحيات الجديدة
    for code in new_permissions:
        perm = Permission.query.filter_by(code=code).first()
        if perm:
            db.session.add(RolePermission(role_id=role.id, permission_id=perm.id))

    db.session.commit()
    print(f"✔ Updated permissions for role: {role_name}")


# ============================================================
#   تحديث Warehouse Manager
# ============================================================

warehouse_manager_permissions = [
    # Inventory
    "stock.view",
    "stock.adjust",
    "stock.correct",
    "stock.transfer",
    "stock.movement",
    "inventory.view",
    "inventory.report_view",

    # Purchases
    "purchase_orders.view",
    "purchase_orders.receive",

    # Sales
    "sales_orders.view",
    "sales_orders.ship",
    "sales_orders.manage_delivery",
    "sales_orders.close",

    # Warehouses
    "warehouses.view",
]

reset_role_permissions("Warehouse Manager", tenant_id=1, new_permissions=warehouse_manager_permissions)


# ============================================================
#   تحديث Warehouse Keeper
# ============================================================

warehouse_keeper_permissions = [
    "stock.view",
    "items.view",
    "inventory.view",
    "warehouses.view",

    "warehouse.pick",
    "warehouse.pack",
    "warehouse.scan",
    "warehouse.putaway",
    "warehouse.count",
]

reset_role_permissions("Warehouse Keeper", tenant_id=1, new_permissions=warehouse_keeper_permissions)