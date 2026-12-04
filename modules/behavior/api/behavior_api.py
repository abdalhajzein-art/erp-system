from flask import Blueprint, jsonify
from rbac.middleware.access_control import permission_required

from modules.behavior.services.services import (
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
@permission_required("logs.view")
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
@permission_required("logs.view")
def api_risky_users():
    return jsonify({"ok": True, "items": get_risky_users()})


@bp.get("/sensitive_usage")
@permission_required("logs.view")
def api_sensitive_usage():
    return jsonify({"ok": True, "items": get_sensitive_usage()})


@bp.get("/denied_attempts")
@permission_required("logs.view")
def api_denied_attempts():
    return jsonify({"ok": True, "items": get_denied_attempts()})


@bp.get("/channel_stats")
@permission_required("logs.view")
def api_channel_stats():
    return jsonify({"ok": True, "items": get_channel_stats()})


@bp.get("/users")
@permission_required("logs.view")
def api_users():
    return jsonify({"ok": True, "items": list_users()})