from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.roles.services import (
    list_roles,
    get_role,
    create_role,
    update_role,
    delete_role,
)

bp = Blueprint("roles_api", __name__, url_prefix="/api/roles")


# ============================================================
#   1) قائمة الأدوار
# ============================================================
@bp.get("")
@require_auth
@permission_required("ROLES_VIEW")
def api_list_roles():
    roles = list_roles()
    return jsonify({"ok": True, "roles": roles})


# ============================================================
#   2) جلب دور واحد
# ============================================================
@bp.get("/<int:id>")
@require_auth
@permission_required("ROLES_VIEW")
def api_get_role(id):
    role = get_role(id)
    if not role:
        return jsonify({"ok": False, "error": "role_not_found"}), 404

    return jsonify({
        "ok": True,
        "role": {
            "id": role.id,
            "name": role.name,
        }
    })


# ============================================================
#   3) إنشاء دور جديد
# ============================================================
@bp.post("")
@require_auth
@permission_required("ROLES_ADD")
def api_create_role():
    data = request.get_json() or {}
    name = data.get("name")

    if not name:
        return jsonify({"ok": False, "error": "name_required"}), 400

    try:
        new_id = create_role({"name": name})
        return jsonify({"ok": True, "id": new_id})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   4) تعديل دور
# ============================================================
@bp.put("/<int:id>")
@require_auth
@permission_required("ROLES_EDIT")
def api_update_role(id):
    data = request.get_json() or {}
    name = data.get("name")

    if not name:
        return jsonify({"ok": False, "error": "name_required"}), 400

    try:
        update_role(id, {"name": name})
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   5) حذف دور
# ============================================================
@bp.delete("/<int:id>")
@require_auth
@permission_required("ROLES_DELETE")
def api_delete_role(id):
    try:
        delete_role(id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400