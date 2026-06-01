from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user

from modules.profile.services.services import update_profile, change_password

bp = Blueprint(
    "profile",
    __name__,
    url_prefix="/profile",
    template_folder="../templates/profile",
    static_folder="../static/profile",
    static_url_path="/static/profile"
)

# ============================================================
# عرض الملف الشخصي
# ============================================================
@bp.route("/")
@login_required
def index():
    return render_template("profile/index.html")


# ============================================================
# تعديل الملف الشخصي
# ============================================================
@bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit():

    if request.method == "POST":
        data = {
            "name": request.form.get("name"),
            "email": request.form.get("email"),
            "phone": request.form.get("phone"),
        }

        file = request.files.get("avatar")

        update_profile(current_user, data, file)

        # تحديث الاسم داخل session
        session["user_name"] = current_user.name

        flash("تم تحديث الملف الشخصي بنجاح", "success")
        return redirect(url_for("profile.index"))

    return render_template("profile/edit.html")


# ============================================================
# تغيير كلمة المرور
# ============================================================
@bp.route("/password", methods=["GET", "POST"])
@login_required
def password():

    if request.method == "POST":
        old = request.form.get("old_password")
        new = request.form.get("new_password")
        confirm = request.form.get("confirm_password")

        result = change_password(current_user, old, new, confirm)

        if result == "wrong_old_password":
            flash("كلمة المرور الحالية غير صحيحة", "danger")
            return redirect(url_for("profile.password"))

        if result == "password_mismatch":
            flash("كلمة المرور الجديدة غير متطابقة", "danger")
            return redirect(url_for("profile.password"))

        flash("تم تغيير كلمة المرور بنجاح", "success")
        return redirect(url_for("profile.index"))

    return render_template("profile/password.html")