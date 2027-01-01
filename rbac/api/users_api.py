from flask import Blueprint, request, jsonify

from rbac.middleware.access_control import permission_required

from users.services.users_service import (
    list_users,
    get_user,
    get_user_role,
    list_roles,
    create_user,
    update_user,
    update_user_role,
    delete_user,
)

bp = Blueprint("users_api", __name__, url_prefix="/api/users")


# ============================================================
#   1) قائمة المستخدمين
# ============================================================
@bp.get("")
@permission_required("users.view")
def api_list_users():
    users = list_users()
    return jsonify({
        "ok": True,
        "users": [
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "is_active": u.is_active
            }
            for u in users
        ]
    })


# ============================================================
#   2) جلب مستخدم واحد + دوره
# ============================================================
@bp.get("/<int:id>")
@permission_required("users.view")
def api_get_user(id):
    user = get_user(id)
    if not user:
        return jsonify({"ok": False, "error": "user_not_found"}), 404

    role_id = get_user_role(id)

    return jsonify({
        "ok": True,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "is_active": user.is_active
        },
        "role_id": role_id
    })


# ============================================================
#   3) جلب كل الأدوار المتاحة
# ============================================================
@bp.get("/roles/all")
@permission_required("users.view")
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
#   4) إنشاء مستخدم جديد
# ============================================================
@bp.post("")
@permission_required("users.add")
def api_create_user():
    data = request.get_json() or {}

    try:
        new_id = create_user(data)
        return jsonify({"ok": True, "id": new_id})
    except ValueError as e:
        if str(e) == "tenant_user_limit_reached":
            return jsonify({
                "ok": False,
                "error": "tenant_user_limit_reached",
                "message": "Tenant has reached its active-user plan limit.",
            }), 409
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   5) تعديل مستخدم
# ============================================================
@bp.put("/<int:id>")
@permission_required("users.edit")
def api_update_user(id):
    data = request.get_json() or {}

    try:
        update_user(id, data)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   6) تحديث دور المستخدم
# ============================================================
@bp.post("/update-role/<int:id>")
@permission_required("users.edit")
def api_update_user_role(id):
    data = request.get_json() or {}
    role_id = data.get("role_id")

    try:
        update_user_role(id, role_id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   7) حذف مستخدم
# ============================================================
@bp.delete("/<int:id>")
@permission_required("users.delete")
def api_delete_user(id):
    try:
        delete_user(id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400