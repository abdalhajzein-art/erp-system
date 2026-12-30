from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required

from rbac.middleware.access_control import permission_required
from rbac.services.roles_service import (
    list_roles,
    get_role,
    create_role,
    update_role,
    delete_role,
)

bp = Blueprint("roles", __name__, url_prefix="/roles")


# ============================================================
#   عرض الأدوار
# ============================================================
@bp.route("/")
@login_required
@permission_required("roles.view")
def index():
    roles = list_roles()
    return render_template("roles/index.html", roles=roles)


# ============================================================
#   إضافة دور
# ============================================================
@bp.route("/create", methods=["GET", "POST"])
@login_required
@permission_required("roles.create")
def create():
    if request.method == "POST":
        name = request.form.get("name", "").strip()

        # حماية: منع إنشاء Owner
        if name.lower() == "owner":
            flash("لا يمكن إنشاء دور باسم Owner — هذا الاسم محجوز للنظام.", "danger")
            return redirect(url_for("roles.create"))

        try:
            role_id = create_role(request.form)
            flash("تمت إضافة الدور بنجاح", "success")

            # توجيه ذكي: بعد الإنشاء ننتقل مباشرة لإدارة الصلاحيات
            return redirect(url_for("rolepermissions.assign", role_id=role_id))

        except Exception as e:
            flash(str(e), "danger")

    return render_template("roles/create.html")


# ============================================================
#   تعديل دور
# ============================================================
@bp.route("/edit/<int:role_id>", methods=["GET", "POST"])
@login_required
@permission_required("roles.edit")
def edit(role_id):
    from rbac.models.roles import Role

    role_obj = Role.query.get_or_404(role_id)

    # حماية Owner — بالاسم لا بمعرّف رقمي
    if role_obj.name == Role.OWNER_ROLE_NAME:
        flash("لا يمكن تعديل بيانات مالك النظام", "danger")
        return redirect(url_for("roles.index"))

    role = {
        "id": role_obj.id,
        "name": role_obj.name,
        "description": role_obj.description,
        "permissions_count": role_obj.role_permissions.count(),
        "users_count": len(role_obj.users),
    }

    if request.method == "POST":
        name = request.form.get("name", "").strip()

        # منع تغيير الاسم إلى Owner
        if name.lower() == "owner":
            flash("لا يمكن تغيير اسم الدور إلى Owner — هذا الاسم محجوز.", "danger")
            return redirect(url_for("roles.edit", role_id=role_id))

        try:
            update_role(role_id, request.form)
            flash("تم تعديل الدور بنجاح", "success")
            return redirect(url_for("roles.index"))

        except Exception as e:
            flash(str(e), "danger")

    return render_template("roles/edit.html", role=role)


# ============================================================
#   حذف دور
# ============================================================
@bp.route("/delete/<int:role_id>", methods=["POST"])
@login_required
@permission_required("roles.delete")
def delete(role_id):

    # حماية Owner
    if role_id == 1:
        flash("لا يمكن حذف مالك النظام", "danger")
        return redirect(url_for("roles.index"))

    try:
        delete_role(role_id)
        flash("تم حذف الدور بنجاح", "success")

    except Exception as e:
        flash(str(e), "danger")

    return redirect(url_for("roles.index"))