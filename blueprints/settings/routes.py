from flask import Blueprint, render_template, request, redirect, url_for, flash

from .services import (
    get_setting,
    set_setting,
    get_settings,
    set_settings,
)

bp = Blueprint("settings", __name__, url_prefix="/settings")


# ============================
#   صفحة الإعدادات الرئيسية
# ============================
@bp.route("/")
def index():
    return render_template("settings/index.html")


# ============================
#   الإعدادات العامة
# ============================
@bp.route("/general", methods=["GET", "POST"])
def general():

    if request.method == "POST":
        data = {
            "system_name": request.form.get("system_name"),
            "language": request.form.get("language"),
            "timezone": request.form.get("timezone"),
        }

        set_settings(data)

        flash("تم تحديث الإعدادات العامة", "success")
        return redirect(url_for("settings.general"))

    settings = get_settings({
        "system_name": "ERP System",
        "language": "ar",
        "timezone": "Asia/Damascus",
    })

    return render_template("settings/general.html", settings=settings)


# ============================
#   إعدادات الشركة
# ============================
@bp.route("/company", methods=["GET", "POST"])
def company():

    if request.method == "POST":
        data = {
            "company_name": request.form.get("company_name"),
            "company_address": request.form.get("company_address"),
            "company_phone": request.form.get("company_phone"),
        }

        set_settings(data)

        flash("تم تحديث إعدادات الشركة", "success")
        return redirect(url_for("settings.company"))

    settings = get_settings({
        "company_name": "",
        "company_address": "",
        "company_phone": "",
    })

    return render_template("settings/company.html", settings=settings)


# ============================
#   إعدادات الأمان
# ============================
@bp.route("/security", methods=["GET", "POST"])
def security():

    if request.method == "POST":
        data = {
            "password_min_length": request.form.get("password_min_length"),
            "session_timeout": request.form.get("session_timeout"),
            "max_login_attempts": request.form.get("max_login_attempts"),
        }

        set_settings(data)

        flash("تم تحديث إعدادات الأمان", "success")
        return redirect(url_for("settings.security"))

    settings = get_settings({
        "password_min_length": "8",
        "session_timeout": "30",
        "max_login_attempts": "5",
    })

    return render_template("settings/security.html", settings=settings)


# ============================
#   إعدادات الإشعارات
# ============================
@bp.route("/notifications", methods=["GET", "POST"])
def notifications():

    if request.method == "POST":
        data = {
            "notify_email": request.form.get("notify_email"),
            "notify_enabled": request.form.get("notify_enabled"),
            "notify_sound": request.form.get("notify_sound"),
        }

        set_settings(data)

        flash("تم تحديث إعدادات الإشعارات", "success")
        return redirect(url_for("settings.notifications"))

    settings = get_settings({
        "notify_email": "",
        "notify_enabled": "off",
        "notify_sound": "default",
    })

    return render_template("settings/notifications.html", settings=settings)