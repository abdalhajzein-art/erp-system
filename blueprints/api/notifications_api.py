from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.notifications.services import (
    list_notifications,
    get_notification,
    create_notification,
    update_notification,
    delete_notification,
)

bp = Blueprint("notifications_api", __name__, url_prefix="/api/notifications")


# ============================================================
#   GET: قائمة الإشعارات
# ============================================================
@bp.get("")
@require_auth
@permission_required("NOTIFICATIONS_VIEW")
def api_list_notifications():
    notifications = list_notifications()
    return jsonify({"ok": True, "notifications": notifications})


# ============================================================
#   GET: إشعار واحد
# ============================================================
@bp.get("/<int:id>")
@require_auth
@permission_required("NOTIFICATIONS_VIEW")
def api_get_notification(id):
    notif = get_notification(id)
    if not notif:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "notification": notif})


# ============================================================
#   POST: إنشاء إشعار
# ============================================================
@bp.post("")
@require_auth
@permission_required("NOTIFICATIONS_ADD")
def api_create_notification():
    data = request.get_json() or {}

    try:
        new_id = create_notification(data)
        return jsonify({"ok": True, "id": new_id})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   PUT: تعديل إشعار
# ============================================================
@bp.put("/<int:id>")
@require_auth
@permission_required("NOTIFICATIONS_EDIT")
def api_update_notification(id):
    data = request.get_json() or {}

    try:
        update_notification(id, data)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   DELETE: حذف إشعار
# ============================================================
@bp.delete("/<int:id>")
@require_auth
@permission_required("NOTIFICATIONS_DELETE")
def api_delete_notification(id):
    try:
        delete_notification(id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400