from flask import Blueprint, request, jsonify, session
from flask_login import login_user

from rbac.models.users import User
from rbac.utils.event_bus import publish_event

bp = Blueprint("session_api", __name__, url_prefix="/api")


@bp.post("/session/login")
def api_session_login():
    """
    API Login (Flask-Login Session)
    POST /api/session/login
    Body (JSON):
    {
        "email": "abd@example.com",
        "password": "1234"
    }
    """

    data = request.get_json(silent=True) or {}

    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"ok": False, "error": "email and password are required"}), 400

    # 1) البحث عن المستخدم
    user = User.query.filter_by(email=email).first()

    if not user or not user.is_active:
        publish_event("LOGIN_FAILED", {
            "email": email,
            "reason": "invalid_user",
            "ip": request.remote_addr,
            "ua": request.headers.get("User-Agent")
        })
        return jsonify({"ok": False, "error": "invalid_credentials"}), 401

    # 2) التحقق من كلمة السر
    if not user.check_password(password):
        publish_event("LOGIN_FAILED", {
            "user_id": user.id,
            "email": email,
            "reason": "wrong_password",
            "ip": request.remote_addr,
            "ua": request.headers.get("User-Agent")
        })
        return jsonify({"ok": False, "error": "invalid_credentials"}), 401

    # 3) تسجيل الدخول عبر Flask-Login
    login_user(user)

    # 4) حفظ session token (اختياري)
    session["user_id"] = user.id

    # 5) تسجيل حدث نجاح الدخول
    publish_event("LOGIN_SUCCESS", {
        "user_id": user.id,
        "email": user.email,
        "ip": request.remote_addr,
        "ua": request.headers.get("User-Agent")
    })

    return jsonify({
        "ok": True,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
        }
    }), 200