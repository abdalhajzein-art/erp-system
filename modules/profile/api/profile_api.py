from flask import Blueprint, request, jsonify, session
from rbac.middleware.access_control import permission_required

from modules.profile.services.services import update_profile, change_password

bp = Blueprint("profile_api", __name__, url_prefix="/api/profile")


# ============================================================
#   GET: بيانات المستخدم الحالي
# ============================================================
@bp.get("")
@permission_required("PROFILE_VIEW")
def api_get_profile():
    user = request.user   # ← بديل current_user

    return jsonify({
        "ok": True,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "phone": user.phone,
            "avatar": user.avatar,
        }
    })


# ============================================================
#   PUT: تعديل الملف الشخصي
# ============================================================
@bp.put("")
@permission_required("profile.edit")
def api_update_profile():
    user = request.user
    data = request.form.to_dict()
    file = request.files.get("avatar")

    try:
        update_profile(user, data, file)

        # تحديث الاسم داخل session (إذا كنت ما زلت تستخدمه في الواجهة)
        session["user_name"] = user.name

        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   PUT: تغيير كلمة المرور
# ============================================================
@bp.put("/password")
@permission_required("profile.edit")
def api_change_password():
    user = request.user
    data = request.get_json() or {}

    old = data.get("old_password")
    new = data.get("new_password")
    confirm = data.get("confirm_password")

    result = change_password(user, old, new, confirm)

    if result == "wrong_old_password":
        return jsonify({"ok": False, "error": "wrong_old_password"}), 400

    if result == "password_mismatch":
        return jsonify({"ok": False, "error": "password_mismatch"}), 400

    return jsonify({"ok": True})