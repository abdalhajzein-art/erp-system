from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.permissions.services import (
    list_permissions,
    get_permission,
    create_permission,
    update_permission,
    delete_permission,
)

bp = Blueprint("permissions_api", __name__, url_prefix="/api/permissions")


# ============================================================
#   GET: قائمة الصلاحيات
# ============================================================
@bp.get("")
@require_auth
@permission_required("PERMISSIONS_VIEW")
def api_list_permissions():
    permissions = list_permissions()
    return jsonify({"ok": True, "permissions": permissions})


# ============================================================
#   GET: صلاحية واحدة
# ============================================================
@bp.get("/<int:id>")
@require_auth
@permission_required("PERMISSIONS_VIEW")
def api_get_permission(id):
    perm = get_permission(id)
    if not perm:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "permission": perm})


# ============================================================
#   POST: إنشاء صلاحية
# ============================================================
@bp.post("")
@require_auth
@permission_required("PERMISSIONS_ASSIGN")
def api_create_permission():
    data = request.get_json() or {}

    try:
        new_id = create_permission(data)
        return jsonify({"ok": True, "id": new_id})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   PUT: تعديل صلاحية
# ============================================================
@bp.put("/<int:id>")
@require_auth
@permission_required("PERMISSIONS_ASSIGN")
def api_update_permission(id):
    data = request.get_json() or {}

    try:
        update_permission(id, data)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   DELETE: حذف صلاحية
# ============================================================
@bp.delete("/<int:id>")
@require_auth
@permission_required("PERMISSIONS_ASSIGN")
def api_delete_permission(id):
    try:
        delete_permission(id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400