from rbac.services.session_service import (
    list_users,
    get_user,
    get_user_roles,
)

from rbac.services.userroles_service import (
    list_roles,
    assign_roles,
)

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from rbac.middleware.access_control import permission_required

bp = Blueprint("userroles", __name__, url_prefix="/userroles")


# ============================
#   عرض المستخدمين وأدوارهم
# ============================
@bp.route("/")
@login_required
@permission_required("userroles.view")
def index():
    users = list_users()
    return render_template("userroles/index.html", users=users)


# ============================
#   إدارة أدوار مستخدم
# ============================
@bp.route("/assign/<int:user_id>", methods=["GET", "POST"])
@login_required
@permission_required("userroles.add")
def assign(user_id):
    user = get_user(user_id)
    roles = list_roles()

    if request.method == "POST":
        selected_roles = request.form.getlist("roles[]")

        try:
            assign_roles(user_id, selected_roles)
            flash("تم تحديث أدوار المستخدم", "success")
            return redirect(url_for("userroles.index"))
        except Exception as e:
            flash(str(e), "danger")

    current_roles = get_user_roles(user_id)

    return render_template(
        "userroles/assign.html",
        user=user,
        roles=roles,
        current_roles=current_roles
    )