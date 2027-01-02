from functools import wraps
from flask import request, jsonify, session, g, render_template, redirect, url_for
from flask_login import current_user
from extensions import db

from rbac.models.users import User
from rbac.models.userroles import UserRole
from rbac.models.rolepermissions import RolePermission
from rbac.models.permissions import Permission
from rbac.models.user_permission_overrides import UserPermissionOverride
from rbac.models.sessions import Session

from rbac.utils.permission_map import PERMISSION_MAP
from rbac.utils.event_bus import publish_event
from rbac.utils.client_ip import client_ip


# ============================================================
#   تحميل صلاحيات المستخدم (مع كاش داخل الطلب)
# ============================================================

from flask import session

def user_inherited_permission_codes(user_id, role_ids=None):
    """
    الصلاحيات الموروثة من أدوار المستخدم فقط (بلا استثناءات فردية).
    role_ids: إن مُرّرت تُستخدم بدل أدوار المستخدم (حالة الانتحال).
    """
    if role_ids is None:
        role_ids = [ur.role_id for ur in UserRole.query.filter_by(user_id=user_id).all()]

    if not role_ids:
        return set()

    return {
        row[0]
        for row in (
            db.session.query(Permission.code)
            .join(RolePermission, Permission.id == RolePermission.permission_id)
            .filter(RolePermission.role_id.in_(role_ids))
            .distinct()
            .all()
        )
    }


def compute_user_permissions(user_id, role_ids=None):
    """
    صلاحيات مستخدم فعّالة — دالة نقية بلا اعتماد على الجلسة:
        effective = (صلاحيات الأدوار ∪ استثناءات المنح) − استثناءات المنع
    """
    base_permissions = user_inherited_permission_codes(user_id, role_ids)

    overrides = UserPermissionOverride.query.filter_by(user_id=user_id).all()
    added = {o.permission.code for o in overrides if o.allow is True}
    removed = {o.permission.code for o in overrides if o.allow is False}
    return (base_permissions | added) - removed


def load_user_permissions(user_id):

    if getattr(g, "_perm_user_id", None) == user_id:
        return getattr(g, "_perm_codes", set())

    # أولاً: إذا في دور منتحَل (impersonated) نستخدمه بدل أدوار المستخدم
    impersonated_role_id = session.get("impersonated_role_id")
    role_ids = [int(impersonated_role_id)] if impersonated_role_id else None

    final_permissions = compute_user_permissions(user_id, role_ids)

    g._perm_user_id = user_id
    g._perm_codes = final_permissions

    return final_permissions


# ============================================================
#   التحقق من امتلاك الصلاحية
# ============================================================

def has_permission(user_id, permission_code):
    return permission_code in load_user_permissions(user_id)


# ============================================================
#   إرسال Event إلى Behavior Engine
# ============================================================

def send_behavior_event(user_id, permission_code, is_allowed):
    perm_def = PERMISSION_MAP.get(permission_code, {})

    publish_event("ACCESS_EVENT", {
        "user_id": user_id,
        "permission_code": permission_code,
        "intent": perm_def.get("intent"),
        "impact": perm_def.get("impact", "IMPACT_LOW"),
        "is_sensitive": perm_def.get("sensitive", False),
        "is_monitored": perm_def.get("monitored", False),
        "channel": perm_def.get("channel", "CHANNEL_SYSTEM"),
        "is_allowed": is_allowed,
        "endpoint": request.path,
        "method": request.method,
        "ip": client_ip(),
        "user_agent": request.headers.get("User-Agent"),
        "device_type": request.headers.get("X-Device-Type"),
        "geo_location": request.headers.get("X-Geo"),
        "raw_data": {
            "args": request.args.to_dict(),
            "json": request.get_json(silent=True),
        },
    })


# ============================================================
#   التحقق الأمني للجلسة
# ============================================================

def validate_session_security():
    sid = session.get("session_id")
    if not sid:
        return True

    s = Session.query.get(sid)
    if not s:
        return True

    if s.force_terminated:
        session.clear()
        return redirect(url_for("session.session_terminated"))

    s.validate_security(
        current_ip=client_ip(),
        current_agent=request.headers.get("User-Agent"),
        current_device_token=session.get("device_token")
    )

    if s.hijack_detected:
        session.clear()
        return redirect(url_for("session.session_terminated"))

    if s.rotation_required:
        session.clear()
        return redirect(url_for("auth.login"))

    s.refresh()
    db.session.commit()

    return True


# ============================================================
#   Permission Decorator
# ============================================================

def permission_required(permission_code):

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):

            # المرحلة 6: فحص أمن الجلسة مرة واحدة لكل طلب (النتيجة تُحفظ على g) — كان
            # يُنفَّذ في كل مصمَّم صلاحية ويُعيد تحميل الجلسة والمستخدم والأدوار بلا داعٍ
            sec = getattr(g, "_session_security_result", None)
            if sec is None:
                sec = validate_session_security()
                g._session_security_result = sec
            if sec is not True:
                return sec

            if not current_user.is_authenticated:
                return redirect(url_for("auth.login", next=request.path))

            if getattr(current_user, "is_suspended", False):
                return redirect(url_for("auth.login"))

            if not getattr(current_user, "is_active", True):
                return redirect(url_for("auth.login"))

            user_id = current_user.id
            allowed = has_permission(user_id, permission_code)

            try:
                send_behavior_event(user_id, permission_code, allowed)
            except Exception:
                pass

            if not allowed:
                if request.path.startswith("/api/"):
                    return jsonify({
                        "error": "forbidden",
                        "permission": permission_code
                    }), 403

                return render_template(
                    "errors/403.html",
                    permission=permission_code
                ), 403

            return func(*args, **kwargs)

        return wrapper

    return decorator


# ============================================================
#   can() — للـ Templates
# ============================================================

def can(permission_code):
    if not current_user.is_authenticated:
        return False

    return has_permission(current_user.id, permission_code)