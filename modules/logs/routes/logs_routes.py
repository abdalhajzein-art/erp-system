from flask import Blueprint, render_template, jsonify, request
from rbac.middleware.access_control import permission_required

from modules.logs.services.services import (
    get_logs_filtered,
    get_log_by_id,
    delete_log
)

bp = Blueprint(
    "logs",
    __name__,
    url_prefix="/logs",
    template_folder="../templates/logs",
    static_folder="../static/logs",
    static_url_path="/static/logs"
)

# ============================================================
#   Logs Dashboard (HTML)
# ============================================================

@bp.route("/")
@permission_required("logs.view")
def index():
    """
    صفحة عرض السجلات (Audit Logs Dashboard)
    """
    # الصفحة تحمّل السجلات عبر /logs/api؛ لا ترقيم صفحات خادمي
    return render_template("logs/index.html", pagination=None)


# ============================================================
#   API: Get Logs (Filtered)
# ============================================================

@bp.route("/api")
@permission_required("logs.view")
def api_list():
    """
    API لعرض السجلات مع الفلترة:
    - type = system / security / business / crud
    - user_id
    - entity
    - entity_id
    - action
    """

    filters = {
        "event_type": request.args.get("type"),
        "user_id": request.args.get("user_id"),
        "entity": request.args.get("entity"),
        "entity_id": request.args.get("entity_id"),
        "action": request.args.get("action"),
    }

    logs = get_logs_filtered(filters)

    return jsonify({
        "ok": True,
        "logs": [log.to_dict() for log in logs]
    })


# ============================================================
#   API: Get Single Log
# ============================================================

@bp.route("/api/<int:log_id>")
@permission_required("logs.view")
def api_single(log_id):
    log = get_log_by_id(log_id)
    if not log:
        return jsonify({"ok": False, "error": "Log not found"}), 404

    return jsonify({"ok": True, "log": log.to_dict()})


# ============================================================
#   API: Delete Log (Admin Only)
# ============================================================

@bp.route("/api/<int:log_id>/delete", methods=["POST"])
@permission_required("logs.view")
def api_delete(log_id):
    ok = delete_log(log_id)
    if not ok:
        return jsonify({"ok": False, "error": "Log not found"}), 404

    return jsonify({"ok": True, "message": "Log deleted"})