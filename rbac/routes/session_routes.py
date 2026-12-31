from flask import Blueprint, render_template, jsonify, request, redirect
from flask_login import login_required, current_user

from rbac.middleware.access_control import permission_required

from rbac.services.session_service import (
    list_users,
    get_user,
    get_user_roles,
    get_session_info,
)

from rbac.services.userroles_service import (
    list_roles,
    assign_roles,
)

from rbac.models.sessions import Session
from extensions import db

bp = Blueprint(
    "session",
    __name__,
    url_prefix="/session",
    template_folder="../templates/session"
)

# ============================================================
#   صفحة الجلسة (HTML)
# ============================================================

@bp.route("/")
@login_required
def session_home():
    # قالب session/session.html غير موجود — صفحة الجلسات الفعلية هي /account/sessions
    return redirect("/account/sessions")


# ============================================================
#   API: معلومات الجلسة
# ============================================================

@bp.route("/api/info")
@login_required
def session_info_api():
    info = get_session_info(current_user.id)
    return jsonify(info)


# ============================================================
#   API: قائمة المستخدمين
# ============================================================

@bp.route("/api/users")
@login_required
@permission_required("users.view")
def api_list_users():
    return jsonify(list_users())


# ============================================================
#   API: تفاصيل مستخدم
# ============================================================

@bp.route("/api/user/<int:user_id>")
@login_required
@permission_required("users.view")
def api_get_user(user_id):
    return jsonify(get_user(user_id))


# ============================================================
#   API: أدوار المستخدم
# ============================================================

@bp.route("/api/user/<int:user_id>/roles")
@login_required
@permission_required("userroles.view")
def api_get_user_roles(user_id):
    return jsonify(get_user_roles(user_id))


# ============================================================
#   API: تعيين أدوار للمستخدم
# ============================================================

@bp.route("/api/user/<int:user_id>/roles", methods=["POST"])
@login_required
@permission_required("userroles.assign")
def api_assign_roles(user_id):
    data = request.get_json() or {}
    role_ids = data.get("roles", [])
    return jsonify(assign_roles(user_id, role_ids))


# ============================================================
#   API: قائمة الأدوار (للاستخدام في الـ UI)
# ============================================================

@bp.route("/api/roles")
@login_required
@permission_required("userroles.view")
def api_list_roles():
    return jsonify(list_roles())


# ============================================================
#   API: جلسات مستخدم (للوحة التحكم)
# ============================================================

@bp.route("/api/user/<int:user_id>/sessions")
@login_required
@permission_required("sessions.view")
def api_user_sessions(user_id):
    sessions = (
        Session.query
        .filter_by(user_id=user_id)
        .order_by(Session.login_at.desc())
        .all()
    )

    data = [
        {
            "id": s.id,
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "login_at": s.login_at.strftime("%Y-%m-%d %H:%M") if s.login_at else None,
            "last_activity_at": s.last_activity_at.strftime("%Y-%m-%d %H:%M") if s.last_activity_at else None,
            "logout_at": s.logout_at.strftime("%Y-%m-%d %H:%M") if s.logout_at else None,
            "is_active": s.is_active,
            "session_type": s.session_type,
            "hijack_detected": s.hijack_detected,
            "rotation_required": s.rotation_required,
            "force_terminated": s.force_terminated,
            "terminated_by": s.terminated_by,
        }
        for s in sessions
    ]

    return jsonify(data)


# ============================================================
#   API: إنهاء جلسة مستخدم (Admin)
# ============================================================

@bp.route("/api/user/<int:user_id>/sessions/<int:sid>/terminate", methods=["POST"])
@login_required
@permission_required("sessions.terminate")
def api_terminate_user_session(user_id, sid):
    s = Session.query.filter_by(id=sid, user_id=user_id).first()

    if not s:
        return jsonify({"error": "session_not_found"}), 404

    if not s.is_active or s.logout_at:
        return jsonify({"status": "already_terminated"}), 200

    s.mark_force_terminated(reason="Terminated by admin via API", by="admin")
    db.session.commit()

    return jsonify({"status": "terminated"}), 200


# ============================================================
#   صفحة: تم إنهاء جلستك
# ============================================================

@bp.route("/terminated")
def session_terminated():
    return render_template("session/session_terminated.html")