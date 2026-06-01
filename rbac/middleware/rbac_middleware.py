from functools import wraps
from flask import request, jsonify, render_template, redirect, url_for, session
from flask_login import current_user, logout_user

from rbac.middleware.access_control import (
    has_permission,
    send_behavior_event,
    load_user_permissions,
)
from rbac.utils.permission_map import PERMISSION_MAP


# ============================================================
#   التحقق من صلاحية الجلسة (الميزة الجديدة)
# ============================================================

def enforce_session_validity():
    """
    يتحقق من أن الجلسة الحالية ما زالت فعّالة.
    إذا logout_at != None → يتم تسجيل خروج المستخدم فورًا.
    """

    try:
        from rbac.models.sessions import Session
    except Exception:
        return  # إذا ما في جدول جلسات، نتجاهل

    session_id = session.get("session_id")
    if not session_id:
        return

    db_session = Session.query.filter_by(id=session_id).first()
    if not db_session:
        logout_user()
        return

    # الجلسة منتهية
    if db_session.logout_at is not None:
        logout_user()
        return


# ============================================================
#   permission_required — النسخة المحسّنة
# ============================================================

def permission_required(permission_code):

    if permission_code not in PERMISSION_MAP:
        raise ValueError(f"Unknown permission code: {permission_code}")

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):

            # -----------------------------------------
            # 1) التحقق من صلاحية الجلسة أولاً
            # -----------------------------------------
            enforce_session_validity()

            # إذا تم تسجيل خروج المستخدم بعد التحقق
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))

            # -----------------------------------------
            # 2) التحقق من الصلاحيات
            # -----------------------------------------
            user_id = current_user.id
            allowed = has_permission(user_id, permission_code)

            # إرسال event إلى Behavior Engine
            try:
                send_behavior_event(user_id, permission_code, allowed)
            except Exception:
                pass

            if not allowed:

                # API
                if request.path.startswith("/api/"):
                    return jsonify({
                        "error": "forbidden",
                        "permission": permission_code
                    }), 403

                # HTML
                return render_template(
                    "errors/403.html",
                    permission=permission_code
                ), 403

            # -----------------------------------------
            # 3) مسموح
            # -----------------------------------------
            return f(*args, **kwargs)

        return wrapper

    return decorator