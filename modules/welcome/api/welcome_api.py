from flask import Blueprint, jsonify, request
from rbac.middleware.access_control import permission_required

from modules.welcome.services.services import get_dashboard_stats

bp = Blueprint("welcome_api", __name__, url_prefix="/api/welcome")


# ============================================================
#   Dashboard Stats API (Session Protected)
# ============================================================
@bp.get("")
@permission_required("dashboard.view")
def api_dashboard_stats():
    stats = get_dashboard_stats()
    return jsonify({
        "ok": True,
        "user_id": request.user.id,
        "stats": stats
    })