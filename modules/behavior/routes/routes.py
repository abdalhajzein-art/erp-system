from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required
from rbac.middleware.access_control import permission_required

from modules.behavior.services.services import (
    get_risky_users,
    get_sensitive_usage,
    get_denied_attempts,
    get_channel_stats,
    list_users,
    log_access_event,
    log_system_event,
    log_business_event,
)

from modules.behavior.models import user_behavior_model
from extensions import db

bp = Blueprint(
    "behavior",
    __name__,
    url_prefix="/behavior",
    template_folder="../templates/behavior"
)


# ============================================================
#   Dashboard Page (HTML)
# ============================================================

@bp.route("/")
@login_required
@permission_required("LOGS_VIEW")
def dashboard():
    """
    Behavior Dashboard:
    - أعلى المستخدمين خطورة
    - أكثر الصلاحيات الحساسة استخدامًا
    - محاولات الوصول المرفوضة
    - تحليل حسب القناة
    """

    try:
        risky_users = get_risky_users()
        sensitive_usage = get_sensitive_usage()
        denied_attempts = get_denied_attempts()
        channel_stats = get_channel_stats()
        users = list_users()

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

    return render_template(
        "behavior/dashboard.html",
        risky_users=risky_users or [],
        sensitive_usage=sensitive_usage or [],
        denied_attempts=denied_attempts or [],
        channel_stats=channel_stats or [],
        users=users or []
    )


# ============================================================
#   API: Get All Events (Filtered)
# ============================================================

@bp.route("/events")
@login_required
@permission_required("LOGS_VIEW")
def get_events():
    """
    API لعرض الأحداث مع الفلترة:
    - type = access / system / business
    - user_id
    - entity
    - permission_code
    """

    q = UserBehavior.query

    event_type = request.args.get("type")
    user_id = request.args.get("user_id")
    entity = request.args.get("entity")
    permission_code = request.args.get("permission_code")

    if event_type:
        q = q.filter(UserBehavior.event_type == event_type)

    if user_id:
        q = q.filter(UserBehavior.user_id == user_id)

    if entity:
        q = q.filter(UserBehavior.entity == entity)

    if permission_code:
        q = q.filter(UserBehavior.permission_code == permission_code)

    q = q.order_by(UserBehavior.created_at.desc()).limit(200)

    rows = q.all()

    return jsonify({
        "ok": True,
        "events": [r.to_dict() for r in rows]
    })


# ============================================================
#   API: Get Single Event
# ============================================================

@bp.route("/event/<int:event_id>")
@login_required
@permission_required("LOGS_VIEW")
def get_event(event_id):
    event = UserBehavior.query.get(event_id)
    if not event:
        return jsonify({"ok": False, "error": "Event not found"}), 404

    return jsonify({"ok": True, "event": event.to_dict()})


# ============================================================
#   API: Delete Event (Admin Only)
# ============================================================

@bp.route("/event/<int:event_id>/delete", methods=["POST"])
@login_required
@permission_required("LOGS_MANAGE")
def delete_event(event_id):
    event = UserBehavior.query.get(event_id)
    if not event:
        return jsonify({"ok": False, "error": "Event not found"}), 404

    db.session.delete(event)
    db.session.commit()

    return jsonify({"ok": True, "message": "Event deleted"})