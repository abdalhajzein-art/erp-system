from flask import Blueprint, render_template, request, redirect, url_for, flash
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from .services import (
    list_permissions,
    get_permission,
    create_permission,
    update_permission,
    delete_permission,
)

bp = Blueprint("permissions", __name__, url_prefix="/permissions")


# ============================
#   عرض الصلاحيات
# ============================
@bp.route("/")
@login_required
@permission_required("PERMISSIONS_VIEW")
def index():
    permissions = list_permissions()
    return render_template("permissions/index.html", permissions=permissions)


# ============================
#   إضافة صلاحية
# ============================
@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("PERMISSIONS_ASSIGN")
def add():
    if request.method == "POST":
        data = {
            "code": request.form.get("code"),
            "description": request.form.get("description"),
        }

        try:
            create_permission(data)
            flash("تمت إضافة الصلاحية بنجاح", "success")
            return redirect(url_for("permissions.index"))
        except Exception:
            flash("رمز الصلاحية مطلوب", "error")

    return render_template("permissions/add.html")


# ============================
#   تعديل صلاحية
# ============================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("PERMISSIONS_ASSIGN")
def edit(id):
    perm = get_permission(id)

    if request.method == "POST":
        data = {
            "code": request.form.get("code"),
            "description": request.form.get("description"),
        }

        try:
            update_permission(id, data)
            flash("تم تعديل الصلاحية بنجاح", "success")
            return redirect(url_for("permissions.index"))
        except Exception:
            flash("رمز الصلاحية مطلوب", "error")

    return render_template("permissions/edit.html", perm=perm)


# ============================
#   حذف صلاحية
# ============================
@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("PERMISSIONS_ASSIGN")
def delete(id):
    delete_permission(id)
    flash("تم حذف الصلاحية", "success")
    return redirect(url_for("permissions.index"))