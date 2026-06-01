from flask import Blueprint, request, jsonify
from flask_login import current_user
from rbac.middleware.access_control import permission_required

from modules.notifications.services.notifications_service import (
    list_user_notifications,
    get_notification_for_user,
    create_notification,
    update_notification,
    delete_notification,
    mark_notification_read,
    mark_all_notifications_read,
)

bp = Blueprint("notifications_api", __name__, url_prefix="/api/notifications")


# ============================================================
#   GET: قائمة الإشعارات للمستخدم الحالي
# ============================================================
@bp.get("")
@permission_required("notifications.view")
def api_list_notifications():
    only_unread = request.args.get("only_unread") == "1"
    limit = request.args.get("limit", type=int)

    notifications = list_user_notifications(
        current_user.id,
        only_unread=only_unread,
        limit=limit,
    )

    return jsonify({
        "ok": True,
        "notifications": [n.to_dict() for n in notifications],
    })


# ============================================================
#   GET: إشعار واحد للمستخدم الحالي
# ============================================================
@bp.get("/<int:id>")
@permission_required("notifications.view")
def api_get_notification(id):
    notif = get_notification_for_user(id, current_user.id)
    if not notif:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "notification": notif.to_dict()})


# ============================================================
#   POST: إنشاء إشعار (إداري/عام)
# ============================================================
@bp.post("")
@permission_required("notifications.add")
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
@permission_required("notifications.edit")
def api_update_notification(id):
    data = request.get_json() or {}

    try:
        update_notification(id, data)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   DELETE: حذف إشعار للمستخدم الحالي
# ============================================================
@bp.delete("/<int:id>")
@permission_required("notifications.delete")
def api_delete_notification(id):
    try:
        delete_notification(id, user_id=current_user.id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   PATCH: تعليم إشعار كمقروء
# ============================================================
@bp.patch("/<int:id>/read")
@permission_required("notifications.view")
def api_mark_read(id):
    ok = mark_notification_read(id, current_user.id)
    if not ok:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True})


# ============================================================
#   PATCH: تعليم كل الإشعارات كمقروءة
# ============================================================
@bp.patch("/read-all")
@permission_required("notifications.view")
def api_mark_all_read():
    mark_all_notifications_read(current_user.id)
    return jsonify({"ok": True})