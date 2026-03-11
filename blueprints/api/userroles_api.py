from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.userroles.services import (
    list_users,
    get_user,
    list_roles,
    get_user_roles,
    assign_roles,
)

bp = Blueprint("userroles_api", __name__, url_prefix="/api/userroles")


# ============================================================
#   1) قائمة المستخدمين
# ============================================================
@bp.get("")
@require_auth
@permission_required("USERROLES_VIEW")
def api_list_users():
    users = list_users()
    return jsonify({"ok": True, "users": users})


# ============================================================
#   2) جلب مستخدم واحد + أدواره
# ============================================================
@bp.get("/<int:user_id>")
@require_auth
@permission_required("USERROLES_VIEW")
def api_get_user(user_id):
    user = get_user(user_id)
    if not user:
        return jsonify({"ok": False, "error": "user_not_found"}), 404

    roles = get_user_roles(user_id)

    return jsonify({
        "ok": True,
        "user": user,
        "roles": roles
    })


# ============================================================
#   3) جلب كل الأدوار المتاحة
# ============================================================
@bp.get("/roles/all")
@require_auth
@permission_required("USERROLES_VIEW")
def api_list_roles():
    roles = list_roles()
    return jsonify({"ok": True, "roles": roles})


# ============================================================
#   4) تحديث أدوار مستخدم
# ============================================================
@bp.post("/assign/<int:user_id>")
@require_auth
@permission_required("USERROLES_ASSIGN")
def api_assign_roles(user_id):
    data = request.get_json() or {}
    selected_roles = data.get("roles", [])

    try:
        assign_roles(user_id, selected_roles)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400