from flask import session, redirect, url_for, request
from functools import wraps
from datetime import datetime, timedelta

from flask_login import current_user, logout_user
from rbac.models.users import User


# ============================================================
#   مسارات المصادقة المسموح بها بدون تسجيل دخول
# ============================================================

AUTH_PATHS = {
    "/auth/login",
    "/auth/register",
    "/auth/forgot",
    "/auth/reset",
}

def is_auth_path(path):
    if path in AUTH_PATHS:
        return True
    if path.startswith("/auth/reset/"):
        return True
    # webhook النشر التلقائي — التحقق من الهوية يتم بتوقيع HMAC لا بجلسة
    if path.startswith("/webhook/"):
        return True
    return False


# ============================================================
#   التحقق من صلاحية الجلسة
# ============================================================

def enforce_session_validity():
    """
    يتحقق من:
    - الجلسة موجودة
    - الجلسة فعّالة
    - الجلسة غير مطرودة
    - الجلسة غير منتهية
    - تدوير الجلسة كل 15 دقيقة
    """

    # ============================================================
    #   SystemOwner Bypass — يدخل بأي ظرف
    # ============================================================
    try:
        if current_user.is_authenticated and getattr(current_user, "is_system_owner", False):
            return
    except Exception:
        pass

    try:
        from rbac.models.sessions import Session
    except Exception:
        return

    session_id = session.get("session_id")
    if not session_id:
        return

    db_session = Session.query.filter_by(id=session_id).first()
    if not db_session:
        logout_user()
        return

    # باقي الكود كما هو...

    # ------------------------------------------------------------
    # 1) الجلسة مطرودة (Force Logout)
    # ------------------------------------------------------------
    if getattr(db_session, "force_terminated", False):
        logout_user()
        return redirect("/session/terminated")

    # ------------------------------------------------------------
    # 2) الجلسة منتهية الصلاحية
    # ------------------------------------------------------------
    if getattr(db_session, "expires_at", None):
        if db_session.expires_at < datetime.utcnow():
            db_session.is_active = False
            db_session.logout_at = datetime.utcnow()
            logout_user()
            return

    # ------------------------------------------------------------
    # 3) الجلسة غير فعّالة
    # ------------------------------------------------------------
    if hasattr(db_session, "is_active") and not db_session.is_active:
        logout_user()
        return

    # ------------------------------------------------------------
    # 4) تدوير الجلسة كل 15 دقيقة
    # ------------------------------------------------------------
    if hasattr(db_session, "last_rotation_at"):
        if datetime.utcnow() - db_session.last_rotation_at > timedelta(minutes=15):
            db_session.last_rotation_at = datetime.utcnow()
            session.modified = True  # تحديث الكوكي
            from extensions import db
            db.session.commit()


# ============================================================
#   login_required — النسخة المحسّنة
# ============================================================

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):

        # 1) تحقق من صلاحية الجلسة
        result = enforce_session_validity()
        if result is not None:
            return result  # redirect إذا لزم

        # 2) إذا المستخدم صار Logged out بعد التحقق
        if not current_user.is_authenticated:
            next_url = request.path
            return redirect(url_for("auth.login", next=next_url))

        # 3) المستخدم معطّل
        if not current_user.is_active:
            logout_user()
            return redirect(url_for("auth.login"))

        # 4) المستخدم موقوف
        if getattr(current_user, "is_suspended", False):
            logout_user()
            return redirect(url_for("auth.login"))

        # 5) إيقاف مؤقت (Lockout)
        if getattr(current_user, "suspended_until", None):
            if current_user.suspended_until > datetime.utcnow():
                logout_user()
                return redirect(url_for("auth.login"))

        return f(*args, **kwargs)

    return wrapper