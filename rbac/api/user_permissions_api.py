# -*- coding: utf-8 -*-
"""
صلاحيات مستخدم: قراءة فعّالة + تعديل استثناء فردي (منح / منع)
--------------------------------------------------------------
effective = (صلاحيات الأدوار ∪ استثناءات المنح) − استثناءات المنع
قواعد:
  - المستخدم الهدف يجب أن ينتمي لشركة المُشرف (مالك النظام أثناء الانتحال مستثنى).
  - الصلاحيات الحسّاسة لا تُمنح ولا تُمنع عبر استثناء فردي.
  - الاستثناء الذي يطابق ما تمنحه الأدوار أصلاً يُحذف بدل تخزينه (لا "ديون استثناءات").
  - كل تغيير يسجّل من فعله (created_by).
"""
from flask import Blueprint, request, jsonify
from flask_login import current_user

from extensions import db
from rbac.middleware.access_control import permission_required, user_inherited_permission_codes, compute_user_permissions

from rbac.models.users import User
from rbac.models.permissions import Permission
from rbac.models.rolepermissions import RolePermission
from rbac.models.user_permission_overrides import UserPermissionOverride
from rbac.services.userroles_service import get_user_roles

bp = Blueprint("user_permissions_api", __name__, url_prefix="/api/user-permissions")


def _tenant_guard_or_none(user_id):
    from modules.tenants.utils import current_tenant_id
    target = User.query.get(user_id)
    if not target:
        return None
    if getattr(current_user, "is_owner", False):
        return target
    allowed_tenant = current_tenant_id() or getattr(current_user, "tenant_id", None)
    if allowed_tenant is None or target.tenant_id != allowed_tenant:
        return None
    return target


def _override_counts(user_id):
    rows = UserPermissionOverride.query.filter_by(user_id=user_id).all()
    return {
        "added": sorted(r.permission.code for r in rows if r.allow is True),
        "removed": sorted(r.permission.code for r in rows if r.allow is False),
    }


# ============================================================
#   1) جلب صلاحيات المستخدم (effective + overrides)
# ============================================================
@bp.get("/<int:user_id>")
@permission_required("permissions.view")
def api_get_user_permissions(user_id):

    if not _tenant_guard_or_none(user_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    effective = sorted(compute_user_permissions(user_id))
    ov = _override_counts(user_id)

    return jsonify({
        "ok": True,
        "effective_permissions": effective,
        "overrides": ov
    })


# ============================================================
#   2) تعديل override لصلاحية مستخدم
# ============================================================
@bp.post("/<int:user_id>/set")
@permission_required("permissions.assign")
def api_set_user_permission(user_id):

    target = _tenant_guard_or_none(user_id)
    if not target:
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    code = data.get("permission_code")
    allow = data.get("allow")

    if not code or not isinstance(allow, bool):
        return jsonify({"ok": False, "error": "missing_or_invalid_fields"}), 400

    perm = Permission.query.filter_by(code=code).first()
    if not perm:
        return jsonify({"ok": False, "error": "permission_not_found"}), 404

    if getattr(perm, "sensitive", False):
        return jsonify({"ok": False, "error": "sensitive_permission"}), 403

    inherited = code in user_inherited_permission_codes(user_id)
    redundant = (allow is inherited)  # نفس نتيجة الأدوار → لا حاجة لاستثناء

    existing = UserPermissionOverride.query.filter_by(user_id=user_id, permission_id=perm.id).first()

    if redundant:
        if existing:
            db.session.delete(existing)
            db.session.commit()
            db.session.expire_all()
        action = "cleared"
    else:
        if existing:
            existing.allow = allow
            existing.created_by = current_user.id
        else:
            db.session.add(UserPermissionOverride(
                user_id=user_id, permission_id=perm.id, allow=allow, created_by=current_user.id
            ))
        db.session.commit()
        db.session.expire_all()
        action = allow and "granted" or "denied"

    effective = compute_user_permissions(user_id)
    return jsonify({
        "ok": True,
        "action": action,
        "code": code,
        "inherited": inherited,
        "effective": code in effective,
        "overrides": _override_counts(user_id),
        "effective_count": len(effective),
    })
