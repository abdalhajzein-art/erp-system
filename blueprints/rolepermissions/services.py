from extensions import db
from models.rolepermissions import RolePermission
from models.roles import Role
from models.permissions import Permission


# ============================
# LIST ROLES
# ============================
def list_roles():
    return Role.query.all()


# ============================
# GET ROLE
# ============================
def get_role(role_id):
    return Role.query.get_or_404(role_id)


# ============================
# LIST PERMISSIONS
# ============================
def list_permissions():
    return Permission.query.all()


# ============================
# GET CURRENT PERMISSIONS FOR ROLE
# ============================
def get_role_permissions(role_id):
    return [
        rp.permission_id
        for rp in RolePermission.query.filter_by(role_id=role_id).all()
    ]


# ============================
# ASSIGN PERMISSIONS TO ROLE
# ============================
def assign_permissions(role_id, permission_ids):
    # حذف القديم
    RolePermission.query.filter_by(role_id=role_id).delete()

    # إضافة الجديد
    for perm_id in permission_ids:
        db.session.add(RolePermission(role_id=role_id, permission_id=int(perm_id)))

    db.session.commit()
    return True