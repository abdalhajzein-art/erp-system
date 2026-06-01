from flask import Blueprint, request, jsonify

from rbac.middleware.access_control import permission_required

from rbac.services.roles_service import (
    list_roles,
    get_role,
    create_role,
    update_role,
    delete_role,
)

bp = Blueprint("roles_api", __name__, url_prefix="/api/roles")


# ============================================================
#   Helpers
# ============================================================

SYSTEM_ROLES = {"OWNER", "ADMIN"}  # أدوار لا يجب حذفها أو تعديلها


def clean_name(name):
    if not name:
        return None
    return name.strip().upper()


# ============================================================
#   1) قائمة الأدوار
# ============================================================
@bp.get("")
@permission_required("roles.view")
def api_list_roles():
    roles = list_roles()
    return jsonify({
        "ok": True,
        "roles": [
            {
                "id": r.id,
                "name": r.name,
                "description": getattr(r, "description", None)
            }
            for r in roles
        ]
    })


# ============================================================
#   2) جلب دور واحد
# ============================================================
@bp.get("/<int:id>")
@permission_required("roles.view")
def api_get_role(id):
    role = get_role(id)
    if not role:
        return jsonify({"ok": False, "error": "role_not_found"}), 404

    return jsonify({
        "ok": True,
        "role": {
            "id": role.id,
            "name": role.name,
            "description": getattr(role, "description", None),
        }
    })


# ============================================================
#   3) إنشاء دور جديد
# ============================================================
@bp.post("")
@permission_required("roles.add")
def api_create_role():
    data = request.get_json() or {}
    name = clean_name(data.get("name"))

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
@permission_required("roles.edit")
def api_update_role(id):
    data = request.get_json() or {}
    name = clean_name(data.get("name"))

    if not name:
        return jsonify({"ok": False, "error": "name_required"}), 400

    role = get_role(id)
    if not role:
        return jsonify({"ok": False, "error": "role_not_found"}), 404

    if role.name in SYSTEM_ROLES:
        return jsonify({"ok": False, "error": "system_role_cannot_be_modified"}), 403

    try:
        update_role(id, {"name": name})
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   5) حذف دور
# ============================================================
@bp.delete("/<int:id>")
@permission_required("roles.delete")
def api_delete_role(id):
    role = get_role(id)
    if not role:
        return jsonify({"ok": False, "error": "role_not_found"}), 404

    if role.name in SYSTEM_ROLES:
        return jsonify({"ok": False, "error": "system_role_cannot_be_deleted"}), 403

    try:
        delete_role(id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400