from flask import Blueprint, request, jsonify

from extensions import db
from rbac.middleware.access_control import permission_required

from rbac.services.userroles_service import (
    list_users,
    get_user,
    list_roles,
    get_user_roles,
    assign_roles,
)

from rbac.models.roles import Role

bp = Blueprint("userroles_api", __name__, url_prefix="/api/userroles")


# ============================================================
#   Helpers
# ============================================================

SYSTEM_ROLES = {"OWNER", "ADMIN"}


def validate_role_ids(role_ids):
    if not isinstance(role_ids, list):
        return False
    return all(isinstance(r, int) for r in role_ids)


# ============================================================
#   1) قائمة المستخدمين
# ============================================================
@bp.get("")
@permission_required("userroles.view")
def api_list_users():
    users = list_users()
    return jsonify({
        "ok": True,
        "users": users
    })


# ============================================================
#   2) جلب مستخدم واحد + دوره الأساسي
# ============================================================
@bp.get("/<int:user_id>")
@permission_required("userroles.view")
def api_get_user(user_id):
    user = get_user(user_id)
    if not user:
        return jsonify({"ok": False, "error": "user_not_found"}), 404

    # جلب أدوار المستخدم
    role_ids = get_user_roles(user_id)

    # نظامك يدعم دور واحد فقط
    role_id = role_ids[0] if role_ids else None

    return jsonify({
        "ok": True,
        "role_id": role_id
    })


# ============================================================
#   2.1) Alias — جلب صلاحيات المستخدم
# ============================================================
@bp.get("/<int:user_id>/permissions")
@permission_required("userroles.view")
def api_user_permissions_alias(user_id):
    # جلب أدوار المستخدم
    role_ids = get_user_roles(user_id)

    if not role_ids:
        return jsonify({"ok": True, "permissions": []})

    # نظامك يدعم دور واحد فقط
    role_id = role_ids[0]

    # جلب صلاحيات الدور (كائنات كاملة)
    from rbac.services.rolepermissions_service import get_role_permissions
    role_permissions = get_role_permissions(role_id)

    # استخراج IDs فقط
    permission_ids = [p["id"] for p in role_permissions]

    # جلب كائنات Permission
    from rbac.models.permissions import Permission
    permissions = Permission.query.filter(Permission.id.in_(permission_ids)).all()

    return jsonify({
        "ok": True,
        "permissions": [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "arabic_name": p.arabic_name,
                "description": p.description,
                "group": p.group
            }
            for p in permissions
        ]
    })


# ============================================================
#   NEW: جلب صلاحيات دور معيّن عبر roleId
# ============================================================
@bp.get("/role/<int:role_id>/permissions")
@permission_required("userroles.view")
def api_get_role_permissions(role_id):
    from rbac.services.rolepermissions_service import get_role_permissions
    from rbac.models.permissions import Permission

    # جلب صلاحيات الدور (IDs)
    role_permissions = get_role_permissions(role_id)
    permission_ids = [p["id"] for p in role_permissions]

    if not permission_ids:
        return jsonify({"ok": True, "permissions": []})

    # جلب كائنات Permission
    permissions = Permission.query.filter(Permission.id.in_(permission_ids)).all()

    return jsonify({
        "ok": True,
        "permissions": [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "arabic_name": p.arabic_name,
                "description": p.description,
                "group": p.group
            }
            for p in permissions
        ]
    })


# ============================================================
#   3) جلب كل الأدوار المتاحة
# ============================================================
@bp.get("/roles/all")
@permission_required("userroles.view")
def api_list_roles():
    roles = list_roles()
    return jsonify({
        "ok": True,
        "roles": roles
    })


# ============================================================
#   3.1) Alias — المودال يطلب /roles وليس /roles/all
# ============================================================
@bp.get("/roles")
@permission_required("userroles.view")
def api_list_roles_alias():
    roles = list_roles()
    return jsonify([
        {"id": r["id"], "name": r["name"]}
        for r in roles
    ])


# ============================================================
#   4) تحديث أدوار مستخدم
# ============================================================
@bp.post("/assign/<int:user_id>")
@permission_required("userroles.assign")
def api_assign_roles(user_id):
    data = request.get_json() or {}
    selected_roles = data.get("roles", [])

    user = get_user(user_id)
    if not user:
        return jsonify({"ok": False, "error": "user_not_found"}), 404

    if not validate_role_ids(selected_roles):
        return jsonify({"ok": False, "error": "invalid_role_ids"}), 400

    all_roles = list_roles()
    db_role_ids = {r["id"] for r in all_roles}

    invalid_ids = [rid for rid in selected_roles if rid not in db_role_ids]
    if invalid_ids:
        return jsonify({
            "ok": False,
            "error": "invalid_role_ids",
            "invalid_ids": invalid_ids
        }), 400

    try:
        assign_roles(user_id, selected_roles)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400
        
# ============================================================
#   NEW: قائمة المستخدمين القابلين للاعتماد (Approvers)
#   مفتوحة لكل المستخدمين المسجلين
# ============================================================
@bp.get("/approvers")
def api_list_approvers():
    from rbac.models.users import User
    from rbac.models.roles import Role
    from rbac.models.rolepermissions import RolePermission
    from rbac.models.permissions import Permission

    # الصلاحية المطلوبة للموافقة
    APPROVE_PERMISSION = "purchase_orders.approve"

    # 1) جلب كل الأدوار التي تملك صلاحية الموافقة
    roles_with_permission = (
        Role.query
        .join(RolePermission, Role.id == RolePermission.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .filter(Permission.code == APPROVE_PERMISSION)
        .all()
    )

    role_ids = [r.id for r in roles_with_permission]

    if not role_ids:
        return jsonify({"ok": True, "users": []})

    # 2) جلب كل المستخدمين الذين يملكون أحد هذه الأدوار
    users = (
        User.query
        .join(User.roles)
        .filter(Role.id.in_(role_ids))
        .all()
    )

    return jsonify({
        "ok": True,
        "users": [
            {"id": u.id, "name": u.name}
            for u in users
        ]
    })