from flask import Blueprint, render_template, request, redirect, url_for, flash
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from .services import (
    list_roles,
    get_role,
    create_role,
    update_role,
    delete_role,
)

bp = Blueprint("roles", __name__, url_prefix="/roles")


# ============================
#   عرض الأدوار
# ============================
@bp.route("/")
@login_required
@permission_required("ROLES_VIEW")
def index():
    roles = list_roles()
    return render_template("roles/index.html", roles=roles)


# ============================
#   إضافة دور
# ============================
@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("ROLES_ADD")
def add():
    if request.method == "POST":
        data = {"name": request.form.get("name")}

        try:
            create_role(data)
            flash("تمت إضافة الدور بنجاح", "success")
            return redirect(url_for("roles.index"))
        except Exception:
            flash("اسم الدور مطلوب", "error")

    return render_template("roles/add.html")


# ============================
#   تعديل دور
# ============================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("ROLES_EDIT")
def edit(id):
    role = get_role(id)

    if request.method == "POST":
        data = {"name": request.form.get("name")}

        try:
            update_role(id, data)
            flash("تم تعديل الدور بنجاح", "success")
            return redirect(url_for("roles.index"))
        except Exception:
            flash("اسم الدور مطلوب", "error")

    return render_template("roles/edit.html", role=role)


# ============================
#   حذف دور
# ============================
@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("ROLES_DELETE")
def delete(id):
    delete_role(id)
    flash("تم حذف الدور", "success")
    return redirect(url_for("roles.index"))