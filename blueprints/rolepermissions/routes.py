from flask import Blueprint, render_template, request, redirect, url_for, flash
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from .services import (
    list_roles,
    get_role,
    list_permissions,
    get_role_permissions,
    assign_permissions,
)

bp = Blueprint("rolepermissions", __name__, url_prefix="/rolepermissions")


# ============================
#   عرض الأدوار فقط
# ============================
@bp.route("/")
@login_required
@permission_required("ROLEPERMISSIONS_VIEW")
def index():
    roles = list_roles()
    return render_template("rolepermissions/index.html", roles=roles)


# ============================
#   إدارة صلاحيات دور معيّن
# ============================
@bp.route("/assign/<int:role_id>", methods=["GET", "POST"])
@login_required
@permission_required("ROLEPERMISSIONS_ASSIGN")
def assign(role_id):
    role = get_role(role_id)
    permissions = list_permissions()

    if request.method == "POST":
        # الاسم الصحيح للحقل كما في HTML
        selected_permissions = request.form.getlist("permissions[]")

        assign_permissions(role_id, selected_permissions)

        flash("تم تحديث صلاحيات الدور بنجاح", "success")
        return redirect(url_for("rolepermissions.assign", role_id=role_id))

    current_permissions = get_role_permissions(role_id)

    return render_template(
        "rolepermissions/assign.html",
        role=role,
        permissions=permissions,
        current_permissions=current_permissions
    )