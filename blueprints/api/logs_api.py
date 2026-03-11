from flask import Blueprint, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.logs.services import list_logs

bp = Blueprint("logs_api", __name__, url_prefix="/api/logs")


# ============================================================
#   API: قائمة السجلات
# ============================================================
@bp.get("")
@require_auth
@permission_required("LOGS_VIEW")
def api_list_logs():
    logs = list_logs()
    return jsonify({
        "ok": True,
        "logs": logs
    })