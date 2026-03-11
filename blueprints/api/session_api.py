from flask import Blueprint, request, jsonify
from werkzeug.security import check_password_hash
from models.users import User
from core.auth_jwt import create_access_token

bp = Blueprint("session_api", __name__, url_prefix="/api")

@bp.post("/session/login")
def api_session_login():
    """
    API Login:
    POST /api/session/login
    Body (JSON):
    {
        "email": "abd.alhajzein@gmail.com",
        "password": "0000"
    }
    """
    data = request.get_json(silent=True) or {}

    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "email and password are required"}), 400

    user = User.query.filter_by(email=email).first()

    if not user or not user.is_active:
        return jsonify({"error": "invalid credentials"}), 401

    if not check_password_hash(user.password, password):
        return jsonify({"error": "invalid credentials"}), 401

    access_token = create_access_token(user.id)

    return jsonify({
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
        }
    }), 200