from flask import Blueprint, request, jsonify, session
from flask_login import login_user
from rbac.models.users import User
from rbac.models.sessions import Session
from rbac.utils.event_bus import publish_event
from extensions import db

bp = Blueprint("auth_api", __name__, url_prefix="/api/auth")


# -----------------------------
# LOGIN (SESSION-ONLY)
# -----------------------------
@bp.post("/login")
def api_login():
    data = request.get_json() or {}

    identifier = (data.get("identifier") or "").strip()
    password = (data.get("password") or "").strip()

    if not identifier or not password:
        return {"ok": False, "error": "missing_credentials"}, 400

    # البحث عن المستخدم عبر email أو name
    user = User.query.filter(
        (User.email == identifier) | (User.name == identifier)
    ).first()

    # فشل: مستخدم غير موجود
    if not user:
        publish_event("LOGIN_FAILED", {
            "identifier": identifier,
            "reason": "user_not_found",
            "ip": request.remote_addr,
            "ua": request.headers.get("User-Agent")
        })
        return {"ok": False, "error": "invalid_credentials"}, 401

    # فشل: مستخدم غير مفعل
    if not user.is_active:
        publish_event("LOGIN_FAILED", {
            "user_id": user.id,
            "identifier": identifier,
            "reason": "inactive_user",
            "ip": request.remote_addr,
            "ua": request.headers.get("User-Agent")
        })
        return {"ok": False, "error": "inactive_user"}, 403

    # فشل: كلمة سر خاطئة
    if not user.check_password(password):
        publish_event("LOGIN_FAILED", {
            "user_id": user.id,
            "identifier": identifier,
            "reason": "wrong_password",
            "ip": request.remote_addr,
            "ua": request.headers.get("User-Agent")
        })
        return {"ok": False, "error": "invalid_credentials"}, 401

    # -----------------------------
    # نجاح: تسجيل الدخول (Session)
    # -----------------------------
    login_user(user)

    # إنشاء جلسة جديدة في جدول sessions
    s = Session.create_new(
        user_id=user.id,
        ip=request.remote_addr,
        user_agent=request.headers.get("User-Agent"),
        device_token=data.get("device_token")
    )
    db.session.add(s)
    db.session.commit()

    # تخزين session_id في Flask session
    session["session_id"] = s.id
    session["device_token"] = data.get("device_token")

    publish_event("LOGIN_SUCCESS", {
        "user_id": user.id,
        "email": user.email,
        "ip": request.remote_addr,
        "ua": request.headers.get("User-Agent")
    })

    return {
        "ok": True,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }