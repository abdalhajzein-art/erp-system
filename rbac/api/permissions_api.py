from flask import Blueprint, jsonify, request

from rbac.middleware.access_control import permission_required
from rbac.utils.permission_map import PERMISSION_MAP

from rbac.services.permissions_service import (
    list_permissions,
    get_permission,
    create_permission,
    update_permission,
    delete_permission,
)

bp = Blueprint("permissions_api", __name__, url_prefix="/api/permissions")


# ============================================================
#   Helpers
# ============================================================

SYSTEM_PERMISSIONS = {
    "roles.view", "roles.add", "roles.edit", "roles.delete",
    "PERMISSIONS_VIEW", "permissions.assign",
    "USERROLES_ASSIGN", "ROLEpermissions.assign"
}

def clean_code(code):
    if not code:
        return None
    return code.strip().upper()


# ============================================================
#   GET: قائمة الصلاحيات
# ============================================================
@bp.get("")
@permission_required("PERMISSIONS_VIEW")
def api_list_permissions():
    permissions = list_permissions()
    return jsonify({
        "ok": True,
        "permissions": [
            {
                "id": p.id,
                "code": p.code,
                "description": p.description,
                "name": getattr(p, "name", None),
                "arabic_name": getattr(p, "arabic_name", None)
            }
            for p in permissions
        ]
    })


# ============================================================
#   GET: صلاحية واحدة
# ============================================================
@bp.get("/<int:id>")
@permission_required("PERMISSIONS_VIEW")
def api_get_permission(id):
    perm = get_permission(id)
    if not perm:
        return jsonify({"ok": False, "error": "permission_not_found"}), 404

    return jsonify({
        "ok": True,
        "permission": {
            "id": perm.id,
            "code": perm.code,
            "description": perm.description,
            "name": getattr(perm, "name", None),
            "arabic_name": getattr(perm, "arabic_name", None)
        }
    })


# ============================================================
#   POST: إنشاء صلاحية
# ============================================================
@bp.post("")
@permission_required("permissions.assign")
def api_create_permission():
    data = request.get_json() or {}

    code = clean_code(data.get("code"))
    if not code:
        return jsonify({"ok": False, "error": "code_required"}), 400

    if code not in PERMISSION_MAP:
        return jsonify({"ok": False, "error": "unknown_permission_code"}), 400

    try:
        new_id = create_permission(data)
        return jsonify({"ok": True, "id": new_id})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   PUT: تعديل صلاحية
# ============================================================
@bp.put("/<int:id>")
@permission_required("permissions.assign")
def api_update_permission(id):
    data = request.get_json() or {}

    perm = get_permission(id)
    if not perm:
        return jsonify({"ok": False, "error": "permission_not_found"}), 404

    if perm.code in SYSTEM_PERMISSIONS:
        return jsonify({"ok": False, "error": "system_permission_cannot_be_modified"}), 403

    try:
        update_permission(id, data)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   DELETE: حذف صلاحية
# ============================================================
@bp.delete("/<int:id>")
@permission_required("permissions.assign")
def api_delete_permission(id):
    perm = get_permission(id)
    if not perm:
        return jsonify({"ok": False, "error": "permission_not_found"}), 404

    if perm.code in SYSTEM_PERMISSIONS:
        return jsonify({"ok": False, "error": "system_permission_cannot_be_deleted"}), 403

    try:
        delete_permission(id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400