from flask import Blueprint, render_template, request, redirect, url_for, flash
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from .services import (
    list_users,
    get_user,
    list_roles,
    get_user_roles,
    assign_roles,
)

bp = Blueprint("userroles", __name__, url_prefix="/userroles")


# ============================
#   عرض المستخدمين وأدوارهم
# ============================
@bp.route("/")
@login_required
@permission_required("USERROLES_VIEW")
def index():
    users = list_users()
    return render_template("userroles/index.html", users=users)


# ============================
#   إدارة أدوار مستخدم
# ============================
@bp.route("/assign/<int:user_id>", methods=["GET", "POST"])
@login_required
@permission_required("USERROLES_ADD")
def assign(user_id):
    user = get_user(user_id)
    roles = list_roles()

    if request.method == "POST":
        selected_roles = request.form.getlist("roles[]")

        assign_roles(user_id, selected_roles)

        flash("تم تحديث أدوار المستخدم", "success")
        return redirect(url_for("userroles.index"))

    current_roles = get_user_roles(user_id)

    return render_template(
        "userroles/assign.html",
        user=user,
        roles=roles,
        current_roles=current_roles
    )