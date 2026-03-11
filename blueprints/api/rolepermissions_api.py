from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.rolepermissions.services import (
    list_roles,
    get_role,
    list_permissions,
    get_role_permissions,
    assign_permissions,
)

bp = Blueprint("rolepermissions_api", __name__, url_prefix="/api/rolepermissions")


# ============================================================
#   1) قائمة الأدوار
# ============================================================
@bp.get("")
@require_auth
@permission_required("ROLEPERMISSIONS_VIEW")
def api_list_roles():
    roles = list_roles()
    return jsonify({"ok": True, "roles": roles})


# ============================================================
#   2) جلب صلاحيات دور معيّن
# ============================================================
@bp.get("/<int:role_id>")
@require_auth
@permission_required("ROLEPERMISSIONS_VIEW")
def api_get_role_permissions(role_id):
    role = get_role(role_id)
    if not role:
        return jsonify({"ok": False, "error": "role_not_found"}), 404

    permissions = get_role_permissions(role_id)
    return jsonify({
        "ok": True,
        "role": {
            "id": role.id,
            "name": role.name,
        },
        "permissions": permissions
    })


# ============================================================
#   3) قائمة كل الصلاحيات المتاحة
# ============================================================
@bp.get("/permissions/all")
@require_auth
@permission_required("ROLEPERMISSIONS_VIEW")
def api_list_all_permissions():
    permissions = list_permissions()
    return jsonify({"ok": True, "permissions": permissions})


# ============================================================
#   4) تحديث صلاحيات دور معيّن
# ============================================================
@bp.post("/assign/<int:role_id>")
@require_auth
@permission_required("ROLEPERMISSIONS_ASSIGN")
def api_assign_permissions(role_id):
    data = request.get_json() or {}
    selected_permissions = data.get("permission_ids", [])

    try:
        assign_permissions(role_id, selected_permissions)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400