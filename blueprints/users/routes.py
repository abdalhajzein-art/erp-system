from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask import abort

from .services import (
    list_users,
    get_user,
    get_user_role,
    list_roles,
    create_user,
    update_user,
    update_user_role,
    delete_user,
    disable_user,
    activate_user,
)

bp = Blueprint("users", __name__, url_prefix="/users")


# ============================
#   عرض المستخدمين
# ============================
@bp.route("/")
def index():
    users = list_users()
    return render_template("users/index.html", users=users)


# ============================
#   صفحة بروفايل المستخدم
# ============================
@bp.route("/profile/<int:id>")
def profile(id):
    user = get_user(id)
    roles = list_roles()
    current_role_id = get_user_role(id)

    return render_template(
        "users/profile.html",
        user=user,
        roles=roles,
        current_role_id=current_role_id
    )


# ============================
#   إضافة مستخدم جديد
# ============================
@bp.route("/add", methods=["GET", "POST"])
def add():
    roles = list_roles()

    if request.method == "POST":
        data = {
            "name": request.form.get("name"),
            "email": request.form.get("email"),
            "password": request.form.get("password"),
            "role_id": request.form.get("role_id"),
        }

        try:
            create_user(data)
            flash("تم إضافة المستخدم وربطه بالدور بنجاح", "success")
            return redirect(url_for("users.index"))

        except ValueError as e:
            error_type = str(e)

            return render_template(
                "users/add.html",
                roles=roles,
                name_error=(error_type == "name_exists"),
                email_error=(error_type == "email_exists"),
                password_error=(error_type == "password_exists")
            )

        except Exception:
            flash("حدث خطأ أثناء إضافة المستخدم", "error")

    return render_template("users/add.html", roles=roles)


# ============================
#   تعديل مستخدم
# ============================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
def edit(id):
    user = get_user(id)
    roles = list_roles()
    current_role_id = get_user_role(id)

    if request.method == "POST":
        data = {
            "name": request.form.get("name"),
            "email": request.form.get("email"),
            "password": request.form.get("password"),
            "role_id": request.form.get("role_id"),
        }

        try:
            update_user(id, data)
            flash("تم تعديل المستخدم بنجاح", "success")
            return redirect(url_for("users.index"))

        except ValueError as e:
            error_type = str(e)

            return render_template(
                "users/edit.html",
                user=user,
                roles=roles,
                current_role_id=current_role_id,
                name_error=(error_type == "name_exists"),
                email_error=(error_type == "email_exists"),
                password_error=(error_type == "password_exists")
            )

        except Exception:
            flash("حدث خطأ أثناء تعديل المستخدم", "error")

    return render_template(
        "users/edit.html",
        user=user,
        roles=roles,
        current_role_id=current_role_id
    )


# ============================
#   تحديث دور المستخدم
# ============================
@bp.route("/update_role/<int:id>", methods=["POST"])
def update_role(id):
    role_id = request.form.get("role_id")

    update_user_role(id, role_id)
    flash("تم تحديث دور المستخدم بنجاح", "success")

    return redirect(url_for("users.profile", id=id))


# ============================
#   تعطيل مستخدم
# ============================
@bp.route("/disable/<int:id>", methods=["POST"])
def disable(id):
    if id == 7:
        flash("لا يمكنك تعطيل حسابك الشخصي", "error")
        return redirect(url_for("users.index"))

    disable_user(id)
    flash("تم تعطيل المستخدم", "success")
    return redirect(url_for("users.index"))


# ============================
#   تفعيل مستخدم
# ============================
@bp.route("/activate/<int:id>", methods=["POST"])
def activate(id):
    activate_user(id)
    flash("تم تفعيل المستخدم", "success")
    return redirect(url_for("users.index"))


# ============================
#   حذف مستخدم
# ============================
@bp.route("/delete/<int:id>", methods=["POST"])
def delete(id):
    if id == 7:
        flash("لا يمكنك حذف حسابك الشخصي", "error")
        return redirect(url_for("users.index"))

    delete_user(id)
    flash("تم حذف المستخدم", "success")
    return redirect(url_for("users.index"))