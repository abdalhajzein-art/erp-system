from flask import Blueprint, request, jsonify

from rbac.middleware.access_control import permission_required
from rbac.utils.permission_map import PERMISSION_MAP

from rbac.services.rolepermissions_service import (
    list_roles,
    get_role,
    list_permissions,
    get_role_permissions,
    assign_permissions,
)

bp = Blueprint("rolepermissions_api", __name__, url_prefix="/api/rolepermissions")


# ============================================================
#   Helpers
# ============================================================

SYSTEM_ROLES = {"OWNER", "ADMIN"}


def validate_permission_ids(permission_ids):
    if not isinstance(permission_ids, list):
        return False
    return all(isinstance(p, int) for p in permission_ids)


# ============================================================
#   1) قائمة الأدوار
# ============================================================
@bp.get("")
@permission_required("rolepermissions.view")
def api_list_roles():
    roles = list_roles()
    return jsonify({
        "ok": True,
        "roles": [
            {"id": r.id, "name": r.name}
            for r in roles
        ]
    })


# ============================================================
#   2) جلب صلاحيات دور معيّن
# ============================================================
@bp.get("/<int:role_id>")
@permission_required("rolepermissions.view")
def api_get_role_permissions(role_id):
    role = get_role(role_id)
    if not role:
        return jsonify({"ok": False, "error": "role_not_found"}), 404

    permissions = get_role_permissions(role_id)

    return jsonify({
        "ok": True,
        "role": {"id": role.id, "name": role.name},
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
#   3) قائمة كل الصلاحيات المتاحة (المسار الأصلي)
# ============================================================
@bp.get("/permissions/all")
@permission_required("rolepermissions.view")
def api_list_all_permissions():
    permissions = list_permissions()  # dicts
    return jsonify({
        "ok": True,
        "permissions": [
            {
                "id": p["id"],
                "code": p["code"],
                "description": p.get("description")
            }
            for p in permissions
        ]
    })


# ============================================================
#   3.1) المسار الجديد المطلوب للمودال
# ============================================================
@bp.get("/permissions")
@permission_required("rolepermissions.view")
def api_list_all_permissions_alias():
    permissions = list_permissions()  # dicts
    return jsonify([
        {
            "id": p["id"],
            "code": p["code"],
            "description": p.get("description"),
            "name": p.get("name"),
            "arabic_name": p.get("arabic_name"),
            "group": p.get("group")
        }
        for p in permissions
    ])


# ============================================================
#   4) تحديث صلاحيات دور معيّن
# ============================================================
@bp.post("/assign/<int:role_id>")
@permission_required("rolepermissions.assign")
def api_assign_permissions(role_id):
    data = request.get_json() or {}
    selected_permissions = data.get("permission_ids", [])

    role = get_role(role_id)
    if not role:
        return jsonify({"ok": False, "error": "role_not_found"}), 404

    if role.name in SYSTEM_ROLES:
        return jsonify({"ok": False, "error": "system_role_cannot_be_modified"}), 403

    if not validate_permission_ids(selected_permissions):
        return jsonify({"ok": False, "error": "invalid_permission_ids"}), 400

    all_db_permissions = list_permissions()  # dicts
    db_perm_ids = {p["id"] for p in all_db_permissions}

    invalid_ids = [pid for pid in selected_permissions if pid not in db_perm_ids]
    if invalid_ids:
        return jsonify({
            "ok": False,
            "error": "invalid_permission_ids",
            "invalid_ids": invalid_ids
        }), 400

    try:
        assign_permissions(role_id, selected_permissions)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400
        
@bp.get("/full/<int:user_id>")
@permission_required("permissions.assign")
def get_full_user_permissions(user_id):

    user = User.query.get_or_404(user_id)

    # 1) الدور الحالي
    role_id = user.role.id if user.role else None

    # 2) صلاحيات الدور الأساسية
    role_permissions = get_role_permissions(role_id)
    role_perm_codes = [p.code for p in role_permissions]

    # 3) كل الصلاحيات
    all_permissions = Permission.query.all()
    all_perms_serialized = [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "arabic_name": p.arabic_name,
            "group": p.group,
            "description": p.description
        }
        for p in all_permissions
    ]

    # 4) overrides
    overrides = UserPermissionOverride.get_overrides_for_user(user_id)
    added = [o.permission.code for o in overrides if o.allow is True]
    removed = [o.permission.code for o in overrides if o.allow is False]

    # 5) الصلاحيات الفعّالة
    effective_permissions = list(load_user_permissions(user_id))

    return jsonify({
        "user_id": user_id,
        "role_id": role_id,
        "role_permissions": role_perm_codes,
        "overrides": {
            "added": added,
            "removed": removed
        },
        "effective_permissions": effective_permissions,
        "all_permissions": all_perms_serialized
    })        