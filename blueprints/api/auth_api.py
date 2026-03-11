from flask import Blueprint, request, jsonify
from werkzeug.security import check_password_hash
from models.users import User
from utils.jwt_utils import create_access_token

bp = Blueprint("auth_api", __name__, url_prefix="/api/auth")


# -----------------------------
# LOGIN (JWT)
# -----------------------------
@bp.post("/login")
def api_login():
    data = request.get_json() or {}

    identifier = (data.get("identifier") or "").strip()
    password = (data.get("password") or "").strip()

    if not identifier or not password:
        return {"ok": False, "error": "missing_credentials"}, 400

    user = User.query.filter(
        (User.email == identifier) | (User.name == identifier)
    ).first()

    if not user or not check_password_hash(user.password, password):
        return {"ok": False, "error": "invalid_credentials"}, 401

    # إنشاء JWT Token
    token = create_access_token(user.id)

    return {
        "ok": True,
        "token": token,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }