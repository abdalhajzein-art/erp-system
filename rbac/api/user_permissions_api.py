from flask import Blueprint, request, jsonify

from extensions import db
from rbac.middleware.access_control import permission_required

from rbac.models.permissions import Permission
from rbac.models.rolepermissions import RolePermission
from rbac.models.user_permission_overrides import UserPermissionOverride
from rbac.services.userroles_service import get_user_roles

bp = Blueprint("user_permissions_api", __name__, url_prefix="/api/user-permissions")


# ============================================================
#   1) جلب صلاحيات المستخدم (effective + overrides)
# ============================================================
@bp.get("/<int:user_id>")
@permission_required("permissions.view")
def api_get_user_permissions(user_id):

    # 1) جلب أدوار المستخدم (IDs)
    role_ids = get_user_roles(user_id)

    # 2) جلب صلاحيات الأدوار عبر جدول الربط RolePermission
    role_permissions = (
        Permission.query
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id.in_(role_ids))
        .all()
    )

    effective = {p.code for p in role_permissions}

    # 3) جلب Overrides
    overrides = UserPermissionOverride.query.filter_by(user_id=user_id).all()

    added = set()
    removed = set()

    for o in overrides:
        perm = Permission.query.get(o.permission_id)
        if not perm:
            continue

        if o.allow:
            added.add(perm.code)
        else:
            removed.add(perm.code)

    # 4) تطبيق Overrides
    effective |= added
    effective -= removed

    return jsonify({
        "ok": True,
        "effective_permissions": list(effective),
        "overrides": {
            "added": list(added),
            "removed": list(removed)
        }
    })


# ============================================================
#   2) تعديل override لصلاحية مستخدم
# ============================================================
@bp.post("/<int:user_id>/set")
@permission_required("permissions.assign")
def api_set_user_permission(user_id):

    data = request.get_json() or {}
    code = data.get("permission_code")
    allow = data.get("allow")

    perm = Permission.query.filter_by(code=code).first()
    if not perm:
        return jsonify({"ok": False, "error": "permission_not_found"}), 404

    # حذف أي override سابق
    UserPermissionOverride.query.filter_by(
        user_id=user_id,
        permission_id=perm.id
    ).delete()

    # إضافة override جديد
    override = UserPermissionOverride(
        user_id=user_id,
        permission_id=perm.id,
        allow=allow
    )
    db.session.add(override)
    db.session.commit()

    return jsonify({"ok": True})