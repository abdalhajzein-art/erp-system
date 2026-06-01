from flask import session, redirect, url_for, request, g
from functools import wraps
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

# مسارات ديناميكية مثل /auth/reset/<token>
def is_auth_path(path):
    if path in AUTH_PATHS:
        return True
    if path.startswith("/auth/reset/"):
        return True
    return False


# ============================================================
#   login_required (نسخة محسّنة للـ Web فقط)
# ============================================================

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):

        # 1) السماح لمسارات المصادقة
        if is_auth_path(request.path):
            return f(*args, **kwargs)

        # 2) التحقق من وجود user_id في session
        user_id = session.get("user_id")
        if not user_id:
            session.clear()
            return redirect(url_for("auth.login"))

        # 3) تحميل المستخدم من قاعدة البيانات
        user = User.query.get(user_id)
        if not user:
            session.clear()
            return redirect(url_for("auth.login"))

        # 4) تخزين المستخدم في g
        g.user = user

        # 5) التحقق من device_token (حماية إضافية)
        device_token = session.get("device_token")
        if not device_token:
            session.clear()
            return redirect(url_for("auth.login"))

        # 6) حماية إضافية: منع الوصول من جلسة منتهية
        if getattr(user, "is_disabled", False):
            session.clear()
            return redirect(url_for("auth.login"))

        return f(*args, **kwargs)

    return wrapper