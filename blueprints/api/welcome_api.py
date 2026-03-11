from flask import Blueprint, jsonify, request
from utils.access_control import require_auth

from blueprints.welcome.services import get_dashboard_stats

bp = Blueprint("welcome_api", __name__, url_prefix="/api/welcome")

# ============================================================
#   Dashboard Stats API (Protected by JWT)
# ============================================================
@bp.get("")
@require_auth
def api_dashboard_stats():
    stats = get_dashboard_stats()
    return jsonify({
        "ok": True,
        "user_id": request.user.id,
        "stats": stats
    })