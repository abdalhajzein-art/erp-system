from flask import session, redirect, url_for, request
from functools import wraps

# المسارات العامة التي لا تحتاج تسجيل دخول
PUBLIC_API_PATHS = [
    "/suppliers/api/list",
    "/warehouses/api/list",
]

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):

        # إذا كان المسار من ضمن المسارات العامة → لا نطبق login_required
        for path in PUBLIC_API_PATHS:
            if request.path.startswith(path):
                return f(*args, **kwargs)

        # Debug لمعرفة أن هذا الملف هو المستخدم فعلاً
        print("🔥 login_required from utils/auth_middleware.py is running")

        # 1) لازم يكون في user_id
        if "user_id" not in session:
            return redirect(url_for("auth.login"))

        # 2) لازم يكون في device_token داخل session
        if "device_token" not in session:
            session.clear()
            return redirect(url_for("auth.login"))

        # 3) السماح بالدخول
        return f(*args, **kwargs)

    return wrapper