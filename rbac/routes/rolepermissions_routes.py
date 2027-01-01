from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required

from rbac.middleware.access_control import permission_required
from rbac.services.rolepermissions_service import (
    list_roles,
    get_role,
    list_permissions,
    get_role_permissions,
    assign_permissions,
    reset_role_permissions_to_default,
)

bp = Blueprint("rolepermissions", __name__, url_prefix="/rolepermissions")


# ============================================================
#   عرض الأدوار فقط
# ============================================================
@bp.route("/")
@login_required
@permission_required("rolepermissions.view")
def index():
    roles = list_roles()
    return render_template("rolepermissions/index.html", roles=roles)


# ============================================================
#   إدارة صلاحيات دور معيّن
# ============================================================
@bp.route("/assign/<int:role_id>", methods=["GET", "POST"])
@login_required
@permission_required("rolepermissions.assign")
def assign(role_id):
    role = get_role(role_id)

    # حماية: منع تعديل صلاحيات Owner
    if role["id"] == 1:
        flash("لا يمكن تعديل صلاحيات مالك النظام", "danger")
        return redirect(url_for("rolepermissions.index"))

    permissions = list_permissions()

    # ============================================================
    #   Grouping Permissions (محسّن)
    # ============================================================
    grouped_permissions = {}
    for perm in permissions:
        prefix = perm["code"].split(".")[0]  # ← تصحيح grouping
        if prefix not in grouped_permissions:
            grouped_permissions[prefix] = []
        grouped_permissions[prefix].append(perm)

    # ============================================================
    #   POST — حفظ الصلاحيات
    # ============================================================
    if request.method == "POST":
        selected_permissions = request.form.getlist("permissions[]")

        try:
            assign_permissions(role_id, selected_permissions)
            flash("تم تحديث صلاحيات الدور بنجاح", "success")
            return redirect(url_for("rolepermissions.assign", role_id=role_id))

        except Exception as e:
            flash(str(e), "danger")

    current_permissions = get_role_permissions(role_id)
    current_permission_ids = {
        perm["id"] if isinstance(perm, dict) else perm.id
        for perm in current_permissions
    }

    return render_template(
        "rolepermissions/assign.html",
        role=role,
        grouped_permissions=grouped_permissions,
        current_permissions=current_permission_ids,
    )


# ============================================================
#   Reset to Default
# ============================================================
@bp.route("/reset/<int:role_id>")
@login_required
@permission_required("rolepermissions.assign")
def reset(role_id):
    role = get_role(role_id)

    # حماية: منع العبث بدور Owner
    if role["id"] == 1:
        flash("لا يمكن إعادة تعيين صلاحيات مالك النظام", "danger")
        return redirect(url_for("rolepermissions.index"))

    try:
        reset_role_permissions_to_default(role_id)
        flash("تمت إعادة تعيين الصلاحيات للوضع الافتراضي", "success")

    except Exception as e:
        flash(str(e), "danger")

    return redirect(url_for("rolepermissions.assign", role_id=role_id))