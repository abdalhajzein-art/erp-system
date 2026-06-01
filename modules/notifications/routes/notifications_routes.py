from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from rbac.middleware.access_control import permission_required

from modules.notifications.services.notifications_service import (
    list_user_notifications,
    get_notification_for_user,
    delete_notification,
    mark_notification_read,
    mark_all_notifications_read,
)

bp = Blueprint(
    "notifications",
    __name__,
    url_prefix="/notifications",
    template_folder="../templates/notifications",
    static_folder="../static/notifications",
    static_url_path="/static/notifications"
)


# ============================
#   قائمة الإشعارات (Inbox)
# ============================
@bp.route("/")
@login_required
@permission_required("notifications.view")
def index():
    notifications = list_user_notifications(current_user.id)
    return render_template("notifications/index.html", notifications=notifications)


# ============================
#   عرض إشعار + تعليم كمقروء
# ============================
@bp.route("/profile/<int:id>")
@login_required
@permission_required("notifications.view")
def profile(id):
    notif = get_notification_for_user(id, current_user.id)
    if not notif:
        flash("الإشعار غير موجود أو غير تابع لك", "error")
        return redirect(url_for("notifications.index"))

    mark_notification_read(id, current_user.id)
    return render_template("notifications/profile.html", notif=notif)


# ============================
#   حذف إشعار
# ============================
@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("notifications.delete")
def delete(id):
    try:
        delete_notification(id, user_id=current_user.id)
        flash("تم حذف الإشعار", "success")
    except Exception:
        flash("لا يمكنك حذف هذا الإشعار", "error")

    return redirect(url_for("notifications.index"))


# ============================
#   تعليم كل الإشعارات كمقروءة
# ============================
@bp.route("/read-all", methods=["POST"])
@login_required
@permission_required("notifications.view")
def read_all():
    mark_all_notifications_read(current_user.id)
    flash("تم تعليم كل الإشعارات كمقروءة", "success")
    return redirect(url_for("notifications.index"))