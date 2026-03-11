from flask import Blueprint, render_template, request, redirect, url_for, flash

from .services import (
    list_notifications,
    get_notification,
    create_notification,
    update_notification,
    delete_notification,
)

bp = Blueprint("notifications", __name__, url_prefix="/notifications")


# ============================
#   قائمة الإشعارات
# ============================
@bp.route("/")
def index():
    notifications = list_notifications()
    return render_template("notifications/index.html", notifications=notifications)


# ============================
#   إضافة إشعار
# ============================
@bp.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        data = {
            "title": request.form.get("title"),
            "message": request.form.get("message"),
            "type": request.form.get("type"),
        }

        try:
            create_notification(data)
            flash("تمت إضافة الإشعار", "success")
            return redirect(url_for("notifications.index"))
        except Exception:
            flash("العنوان مطلوب", "error")

    return render_template("notifications/add.html")


# ============================
#   تعديل إشعار
# ============================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
def edit(id):
    notif = get_notification(id)

    if request.method == "POST":
        data = {
            "title": request.form.get("title"),
            "message": request.form.get("message"),
            "type": request.form.get("type"),
        }

        try:
            update_notification(id, data)
            flash("تم تعديل الإشعار", "success")
            return redirect(url_for("notifications.index"))
        except Exception:
            flash("العنوان مطلوب", "error")

    return render_template("notifications/edit.html", notif=notif)


# ============================
#   عرض إشعار
# ============================
@bp.route("/profile/<int:id>")
def profile(id):
    notif = get_notification(id)
    return render_template("notifications/profile.html", notif=notif)


# ============================
#   حذف إشعار
# ============================
@bp.route("/delete/<int:id>", methods=["POST"])
def delete(id):
    delete_notification(id)
    flash("تم حذف الإشعار", "success")
    return redirect(url_for("notifications.index"))