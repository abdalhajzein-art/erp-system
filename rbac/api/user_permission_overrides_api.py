# -*- coding: utf-8 -*-
"""
صلاحيات مستخدم كاملة + إعادة ضبط الاستثناءات
----------------------------------------------
يعمل مع (وليس بدلاً من) rbac/api/user_permissions_api.py التي تخدم
GET /api/user-permissions/<id> و POST /api/user-permissions/<id>/set.
كل مسار هنا يتحقق أن المستخدم الهدف ينتمي لشركة المُشرف نفسها.
"""
from flask import Blueprint, request, jsonify

from extensions import db

from rbac.models.users import User
from rbac.models.permissions import Permission
from rbac.models.user_permission_overrides import UserPermissionOverride
from rbac.middleware.access_control import permission_required

from rbac.services.userroles_service import get_user_role, list_roles
from rbac.services.rolepermissions_service import list_permissions

from rbac.utils.permission_map import ROLE_ARABIC_MAP

bp = Blueprint("user_permission_overrides_api", __name__, url_prefix="/api/user-permissions")


# ============================================================
#   0) حارس الشركة — لا يجوز إدارة صلاحيات مستخدم من شركة أخرى
#      (مالك النظام أثناء الانتحال فقط يُسمح له بعبور الشركات)
# ============================================================

def _tenant_guard_or_none(user_id):
    """يرجع المستخدم الهدف إن كان مسموحاً، وإلا None (والمسار يُرجع 403/404)."""
    from modules.tenants.utils import current_tenant_id
    from flask_login import current_user

    target = User.query.get(user_id)
    if not target:
        return None

    if getattr(current_user, "is_owner", False):
        return target

    allowed_tenant = current_tenant_id() or getattr(current_user, "tenant_id", None)
    if allowed_tenant is None or target.tenant_id != allowed_tenant:
        return None

    return target


def _forbidden():
    return jsonify({"ok": False, "error": "forbidden"}), 403


# ============================================================
#   1) الصلاحيات الكاملة لمستخدم — يغذّي مودال «إدارة المستخدم»
# ============================================================
@bp.get("/full/<int:user_id>")
@permission_required("permissions.view")
def get_full_user_permissions(user_id):

    target = _tenant_guard_or_none(user_id)
    if not target:
        return _forbidden()

    # 1) أدوار المستخدم فعلياً (النموذج يسمح بأكثر من دور)
    from rbac.models.userroles import UserRole
    user_role_ids = [ur.role_id for ur in UserRole.query.filter_by(user_id=user_id).all()]
    role_id = user_role_ids[0] if user_role_ids else None

    # 2) كل الأدوار (للاختيار) — مع تعريب جاهز
    roles = list_roles()
    roles_payload = [
        {
            "id": r["id"],
            "name": r["name"],
            "arabic_name": ROLE_ARABIC_MAP.get(r["name"], r["name"])
        }
        for r in roles
    ]

    # 3) صلاحيات الأدوار الموروثة (بدون استثناءات) — من الدالة النقية لا من جلسة المشاهد
    from rbac.middleware.access_control import (
        user_inherited_permission_codes,
        compute_user_permissions,
    )
    inherited = sorted(user_inherited_permission_codes(user_id))
    effective = sorted(compute_user_permissions(user_id))

    # أسماء أدوار المستخدم فعلياً (قد تختلف عن القائمة القابلة للاختيار)
    from rbac.models.roles import Role
    user_roles = []
    if user_role_ids:
        for r in Role.query.filter(Role.id.in_(user_role_ids)).all():
            user_roles.append({"id": r.id, "name": r.name, "arabic_name": ROLE_ARABIC_MAP.get(r.name, r.name)})

    # 4) كل الصلاحيات
    all_perms = list_permissions()
    all_perms_payload = [
        {
            "id": p["id"],
            "code": p["code"],
            "name": p.get("name"),
            "arabic_name": p.get("arabic_name"),
            "group": p.get("group"),
            "description": p.get("description"),
            "sensitive": bool(p.get("sensitive", False)),
        }
        for p in all_perms
    ]

    # 5) الاستثناءات الفردية
    overrides = UserPermissionOverride.query.filter_by(user_id=user_id).all()
    perm_by_id = {p.id: p for p in Permission.query.all()}
    added = [perm_by_id[o.permission_id].code for o in overrides if o.allow is True and o.permission_id in perm_by_id]
    removed = [perm_by_id[o.permission_id].code for o in overrides if o.allow is False and o.permission_id in perm_by_id]

    return jsonify({
        "ok": True,
        "user": {
            "id": target.id,
            "name": target.name or target.username,
            "email": target.email,
            "is_active": bool(getattr(target, "is_active", True)),
        },
        "user_id": user_id,
        "role_id": role_id,
        "user_role_ids": user_role_ids,
        "user_roles": user_roles,
        "roles": roles_payload,
        "role_permissions": inherited,          # توافق خلفي: كانت صلاحيات الدور
        "inherited_permissions": inherited,
        "overrides": {"added": added, "removed": removed},
        "effective_permissions": effective,
        "all_permissions": all_perms_payload,
    })


# ============================================================
#   2) Reset — استثناءات المستخدم كاملة → الوضع الموروث من الدور
# ============================================================
@bp.post("/<int:user_id>/reset")
@permission_required("permissions.assign")
def reset_overrides(user_id):

    target = _tenant_guard_or_none(user_id)
    if not target:
        return _forbidden()

    deleted = UserPermissionOverride.query.filter_by(user_id=user_id).delete()
    db.session.commit()
    db.session.expire_all()

    return jsonify({"ok": True, "status": "reset_done", "removed": int(deleted or 0)})
