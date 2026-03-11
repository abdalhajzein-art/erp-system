from flask import Blueprint, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.behavior.services import (
    get_risky_users,
    get_sensitive_usage,
    get_denied_attempts,
    get_channel_stats,
    list_users,
)

bp = Blueprint("behavior_api", __name__, url_prefix="/api/behavior")


# ============================================================
# Dashboard API (كل البيانات)
# ============================================================
@bp.get("/dashboard")
@require_auth
@permission_required("LOGS_VIEW")
def api_dashboard():
    return jsonify({
        "ok": True,
        "risky_users": get_risky_users(),
        "sensitive_usage": get_sensitive_usage(),
        "denied_attempts": get_denied_attempts(),
        "channel_stats": get_channel_stats(),
        "users": list_users()
    })


# ============================================================
# API منفصلة لكل قسم
# ============================================================
@bp.get("/risky_users")
@require_auth
@permission_required("LOGS_VIEW")
def api_risky_users():
    return jsonify({"ok": True, "items": get_risky_users()})


@bp.get("/sensitive_usage")
@require_auth
@permission_required("LOGS_VIEW")
def api_sensitive_usage():
    return jsonify({"ok": True, "items": get_sensitive_usage()})


@bp.get("/denied_attempts")
@require_auth
@permission_required("LOGS_VIEW")
def api_denied_attempts():
    return jsonify({"ok": True, "items": get_denied_attempts()})


@bp.get("/channel_stats")
@require_auth
@permission_required("LOGS_VIEW")
def api_channel_stats():
    return jsonify({"ok": True, "items": get_channel_stats()})


@bp.get("/users")
@require_auth
@permission_required("LOGS_VIEW")
def api_users():
    return jsonify({"ok": True, "items": list_users()})