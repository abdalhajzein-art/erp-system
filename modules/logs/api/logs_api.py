from flask import Blueprint, jsonify
from rbac.middleware.access_control import permission_required

from modules.logs.services.services import list_logs

bp = Blueprint("logs_api", __name__, url_prefix="/api/logs")


# ============================================================
#   API: قائمة السجلات
# ============================================================
@bp.get("")
@permission_required("LOGS_VIEW")
def api_list_logs():
    logs = list_logs()
    return jsonify({
        "ok": True,
        "logs": logs
    })