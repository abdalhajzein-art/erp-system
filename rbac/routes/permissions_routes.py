from rbac.services.permissions_service import (
    list_permissions,
    get_permission,
    create_permission,
    update_permission,
    delete_permission,
)

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from rbac.middleware.access_control import permission_required

bp = Blueprint("permissions", __name__, url_prefix="/permissions")


# ============================================================
#   عرض جميع الصلاحيات
# ============================================================
@bp.route("/")
@login_required
@permission_required("permissions.view")
def index():
    permissions = list_permissions()
    return render_template("permissions/index.html", permissions=permissions)


# ============================================================
#   إضافة صلاحية جديدة
# ============================================================
@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("permissions.assign")
def add():
    if request.method == "POST":
        data = {
            "code": request.form.get("code"),
            "name": request.form.get("name"),
            "arabic_name": request.form.get("arabic_name"),
            "description": request.form.get("description"),
            "intent": request.form.get("intent"),
            "impact": request.form.get("impact"),
            "sensitive": bool(request.form.get("sensitive")),
            "monitored": bool(request.form.get("monitored")),
            "channel": request.form.get("channel"),
            "group": request.form.get("group"),
        }

        try:
            create_permission(data)
            flash("تمت إضافة الصلاحية بنجاح", "success")
            return redirect(url_for("permissions.index"))
        except Exception as e:
            flash(str(e), "danger")

    return render_template("permissions/add.html")


# ============================================================
#   تعديل صلاحية
# ============================================================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("permissions.assign")
def edit(id):
    perm = get_permission(id)

    if request.method == "POST":
        data = {
            "code": request.form.get("code"),
            "name": request.form.get("name"),
            "arabic_name": request.form.get("arabic_name"),
            "description": request.form.get("description"),
            "intent": request.form.get("intent"),
            "impact": request.form.get("impact"),
            "sensitive": bool(request.form.get("sensitive")),
            "monitored": bool(request.form.get("monitored")),
            "channel": request.form.get("channel"),
            "group": request.form.get("group"),
        }

        try:
            update_permission(id, data)
            flash("تم تعديل الصلاحية بنجاح", "success")
            return redirect(url_for("permissions.index"))
        except Exception as e:
            flash(str(e), "danger")

    return render_template("permissions/edit.html", perm=perm)


# ============================================================
#   حذف صلاحية
# ============================================================
@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("permissions.assign")
def delete(id):
    try:
        delete_permission(id)
        flash("تم حذف الصلاحية", "success")
    except Exception as e:
        flash(str(e), "danger")

    return redirect(url_for("permissions.index"))