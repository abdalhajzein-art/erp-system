from flask import Blueprint, request, jsonify
from extensions import db

from rbac.models.users import User
from rbac.models.permissions import Permission
from rbac.models.user_permission_overrides import UserPermissionOverride
from rbac.middleware.access_control import permission_required, load_user_permissions

from rbac.services.userroles_service import get_user_role, list_roles
from rbac.services.rolepermissions_service import (
    get_role_permissions,
    list_permissions,
)

# 🔥 استيراد خريطة التعريب
from rbac.utils.permission_map import ROLE_ARABIC_MAP

bp = Blueprint("user_permission_overrides_api", __name__, url_prefix="/api/user-permissions")


# ============================================================
#   1) API قديم — جلب الصلاحيات الفعّالة + overrides فقط
# ============================================================
@bp.get("/<int:user_id>")
@permission_required("permissions.assign")
def get_user_permissions(user_id):

    user = User.query.get_or_404(user_id)

    effective_permissions = load_user_permissions(user_id)

    overrides = UserPermissionOverride.get_overrides_for_user(user_id)
    added = [o.permission.code for o in overrides if o.allow is True]
    removed = [o.permission.code for o in overrides if o.allow is False]

    return jsonify({
        "user_id": user_id,
        "effective_permissions": list(effective_permissions),
        "overrides": {
            "added": added,
            "removed": removed
        }
    })


# ============================================================
#   2) API جديد — النسخة الكاملة للمودال
# ============================================================
@bp.get("/full/<int:user_id>")
@permission_required("permissions.assign")
def get_full_user_permissions(user_id):

    user = User.query.get_or_404(user_id)

    # 1) الدور الحالي
    role_id = get_user_role(user_id)

    # 2) كل الأدوار (للدروب داون) — مع تعريب جاهز
    roles = list_roles()
    roles_payload = [
        {
            "id": r["id"],
            "name": r["name"],
            "arabic_name": ROLE_ARABIC_MAP.get(r["name"], r["name"])
        }
        for r in roles
    ]

    # 3) صلاحيات الدور الأساسية (dicts)
    role_perms = get_role_permissions(role_id) if role_id else []
    role_perm_codes = [p["code"] for p in role_perms]

    # 4) كل الصلاحيات (dicts)
    all_perms = list_permissions()
    all_perms_payload = [
        {
            "id": p["id"],
            "code": p["code"],
            "name": p.get("name"),
            "arabic_name": p.get("arabic_name"),
            "group": p.get("group"),
            "description": p.get("description"),
        }
        for p in all_perms
    ]

    # 5) overrides
    overrides = UserPermissionOverride.get_overrides_for_user(user_id)
    added = [o.permission.code for o in overrides if o.allow is True]
    removed = [o.permission.code for o in overrides if o.allow is False]

    # 6) الصلاحيات الفعّالة
    effective_permissions = list(load_user_permissions(user_id))

    return jsonify({
        "user_id": user_id,
        "role_id": role_id,
        "roles": roles_payload,  # 🔥 الآن فيها arabic_name
        "role_permissions": role_perm_codes,
        "overrides": {
            "added": added,
            "removed": removed
        },
        "effective_permissions": effective_permissions,
        "all_permissions": all_perms_payload
    })


# ============================================================
#   3) إضافة override
# ============================================================
@bp.post("/<int:user_id>/set")
@permission_required("permissions.assign")
def set_override(user_id):

    data = request.json or {}
    permission_code = data.get("permission_code")
    allow = data.get("allow")

    if permission_code is None or allow is None:
        return jsonify({"error": "missing fields"}), 400

    perm = Permission.query.filter_by(code=permission_code).first()
    if not perm:
        return jsonify({"error": "invalid permission"}), 404

    UserPermissionOverride.set_override(
        user_id=user_id,
        permission_id=perm.id,
        allow=bool(allow)
    )

    return jsonify({"status": "success"})


# ============================================================
#   4) حذف override
# ============================================================
@bp.delete("/<int:user_id>/remove")
@permission_required("permissions.assign")
def remove_override(user_id):

    data = request.json or {}
    permission_code = data.get("permission_code")

    if not permission_code:
        return jsonify({"error": "missing permission_code"}), 400

    perm = Permission.query.filter_by(code=permission_code).first()
    if not perm:
        return jsonify({"error": "invalid permission"}), 404

    UserPermissionOverride.remove_override(
        user_id=user_id,
        permission_id=perm.id
    )

    return jsonify({"status": "success"})


# ============================================================
#   5) Reset — استعادة الوضع الافتراضي
# ============================================================
@bp.post("/<int:user_id>/reset")
@permission_required("permissions.assign")
def reset_overrides(user_id):

    UserPermissionOverride.query.filter_by(user_id=user_id).delete()
    db.session.commit()

    db.session.expire_all()

    return jsonify({"status": "reset_done"})