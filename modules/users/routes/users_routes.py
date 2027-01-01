from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from extensions import db
from rbac.middleware.access_control import permission_required
from rbac.utils.permission_map import ROLE_ARABIC_MAP

from modules.users.services.users_service import (
    list_users,
    get_user,
    get_user_role,
    create_user,
    update_user,
    update_user_role,
    delete_user,
    disable_user,
    activate_user,
)
from modules.billing.entitlements import user_limit_for_tenant
from modules.tenants.models.tenant_model import Tenant

# لم نعد نستخدم list_roles العامة، سنجلب الأدوار من Role مع tenant_id
from rbac.models.roles import Role

# استدعاء خدمة إنهاء الجلسات
from rbac.services.session_service import terminate_sessions as terminate_user_sessions

bp = Blueprint(
    "users",
    __name__,
    url_prefix="/users"
)


# Helper: فلترة الأدوار لإخفاء Owner
def filter_roles_for_assignment(roles):
    filtered = []
    for r in roles:
        is_owner_flag = getattr(r, "is_owner", False)
        if is_owner_flag:
            continue
        if getattr(r, "name", None) == "Owner":
            continue
        filtered.append(r)
    return filtered


def get_tenant_roles_for_current_user():
    """
    جلب الأدوار الخاصة بالشركة الحالية فقط (حسب tenant_id للمستخدم الحالي)
    مع إخفاء دور Owner من القائمة.
    """
    if not current_user or current_user.tenant_id is None:
        return []

    roles = Role.query.filter_by(tenant_id=current_user.tenant_id).all()
    roles = filter_roles_for_assignment(roles)
    return roles


# ============================
#   عرض المستخدمين
# ============================
@bp.route("/")
@login_required
@permission_required("users.view")
def index():
    # 🌟 تم إصلاح الخطأ: الـ Service الآن يتكفل تماماً بإرجاع حقل name معالج وجاهز كقاموس ونظيف من الـ None
    users = list_users()

    # جلب أدوار الشركة الحالية (بدون Owner)
    roles = get_tenant_roles_for_current_user()
    tenant = db.session.get(Tenant, current_user.tenant_id) if current_user.tenant_id else None
    active_user_count = sum(1 for user in users if user.get("is_active"))

    return render_template(
        "users/index.html",
        users=users,
        roles=roles,
        ROLE_ARABIC_MAP=ROLE_ARABIC_MAP,
        active_user_count=active_user_count,
        user_limit=user_limit_for_tenant(tenant) if tenant else None,
    )


# ============================
#   صفحة بروفايل المستخدم
# ============================
@bp.route("/profile/<int:id>")
@login_required
@permission_required("users.view")
def profile(id):
    user = get_user(id)

    # 🌟 تأمين حقل الاسم داخل صفحة البروفايل أيضاً في حال كان كائناً
    if user and not getattr(user, "name", None):
        if getattr(user, "is_owner", False):
            user.name = "مالك الشركة"
        elif getattr(user, "email", None):
            user.name = user.email.split('@')[0]
        else:
            user.name = getattr(user, "username", "مستخدم النظام")

    # أدوار الشركة الحالية فقط
    roles = get_tenant_roles_for_current_user()
    current_role_id = get_user_role(id)

    # مالك النظام لا نعرض له أدوار
    if getattr(user, "is_owner", False):
        roles = []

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
@login_required
@permission_required("users.add")
def add():
    roles = get_tenant_roles_for_current_user()

    is_modal = request.args.get("modal") == "1"
    template_name = "users/modal_edit.html" if is_modal else "users/add.html"

    form_action = url_for("users.add")

    if request.method == "POST":
        role_id = request.form.get("role_id")

        # حماية دور مالك النظام
        if str(role_id) == "1":
            flash("لا يمكن تعيين دور مالك النظام لأي مستخدم جديد", "error")
            return render_template(template_name, roles=roles, user=None, form_action=form_action)

        # التحقق من أن الدور من نفس الشركة
        role = Role.query.get(role_id) if role_id else None
        if not role or role.tenant_id != current_user.tenant_id:
            flash("لا يمكن تعيين دور من شركة مختلفة", "error")
            return render_template(template_name, roles=roles, user=None, form_action=form_action)

        data = {
            "username": request.form.get("username"),
            "name": request.form.get("username"),  # تخزين اسم العرض الافتراضي للمستخدم الجديد لضمان عدم تركه None
            "email": request.form.get("email"),
            "password": request.form.get("password"),
            "role_id": role_id,
            "tenant_id": current_user.tenant_id,
        }

        try:
            create_user(data)
            flash("تم إضافة المستخدم وربطه بالدور بنجاح", "success")
            return redirect(url_for("users.index"))

        except ValueError as e:
            error_type = str(e)
            return render_template(
                template_name,
                roles=roles,
                user=None,
                form_action=form_action,
                username_error=(error_type == "username_exists"),
                email_error=(error_type == "email_exists"),
                password_error=(error_type == "password_exists"),
                plan_limit_error=(error_type == "tenant_user_limit_reached"),
            )

        except Exception:
            flash("حدث خطأ أثناء إضافة المستخدم", "error")

    return render_template(template_name, roles=roles, user=None, form_action=form_action)


# ============================
#   تعديل مستخدم
# ============================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("users.edit")
def edit(id):
    user = get_user(id)

    roles = get_tenant_roles_for_current_user()
    current_role_id = get_user_role(id)

    if getattr(user, "is_owner", False):
        roles = []

    is_modal = request.args.get("modal") == "1"
    template_name = "users/modal_edit.html"

    form_action = url_for("users.edit", id=id)

    if request.method == "POST":
        role_id = request.form.get("role_id")

        if getattr(user, "is_owner", False):
            role_id = current_role_id
        else:
            if str(role_id) == "1":
                flash("لا يمكن تعيين دور مالك النظام", "error")
                return render_template(
                    template_name,
                    user=user,
                    roles=roles,
                    current_role_id=current_role_id,
                    form_action=form_action
                )

            role = Role.query.get(role_id) if role_id else None
            if not role or role.tenant_id != current_user.tenant_id:
                flash("لا يمكن تعيين دور من شركة مختلفة", "error")
                return render_template(
                    template_name,
                    user=user,
                    roles=roles,
                    current_role_id=current_role_id,
                    form_action=form_action
                )

        data = {
            "username": request.form.get("username"),
            "name": request.form.get("username"),  # تحديث حقل الاسم منعاً لظهور فارغ
            "email": request.form.get("email"),
            "password": request.form.get("password"),
            "role_id": role_id,
        }

        try:
            update_user(id, data)
            flash("تم تعديل المستخدم بنجاح", "success")
            return redirect(url_for("users.index"))

        except ValueError as e:
            error_type = str(e)
            return render_template(
                template_name,
                user=user,
                roles=roles,
                current_role_id=current_role_id,
                form_action=form_action,
                username_error=(error_type == "username_exists"),
                email_error=(error_type == "email_exists"),
                password_error=(error_type == "password_exists")
            )

        except Exception:
            flash("حدث خطأ أثناء تعديل المستخدم", "error")

    return render_template(
        template_name,
        user=user,
        roles=roles,
        current_role_id=current_role_id,
        form_action=form_action
    )


# ============================
#   تحديث دور المستخدم
# ============================
@bp.route("/update_role/<int:id>", methods=["POST"])
@login_required
@permission_required("users.edit")
def update_role(id):
    user = get_user(id)

    if getattr(user, "is_owner", False):
        flash("لا يمكن تغيير دور مالك النظام", "error")
        return redirect(url_for("users.profile", id=id))

    role_id = request.form.get("role_id")

    if str(role_id) == "1":
        flash("لا يمكن تعيين دور مالك النظام", "error")
        return redirect(url_for("users.profile", id=id))

    # التحقق من أن الدور من نفس الشركة
    role = Role.query.get(role_id) if role_id else None
    if not role or role.tenant_id != current_user.tenant_id:
        flash("لا يمكن تعيين دور من شركة مختلفة", "error")
        return redirect(url_for("users.profile", id=id))

    update_user_role(id, role_id)
    flash("تم تحديث دور المستخدم بنجاح", "success")

    return redirect(url_for("users.profile", id=id))


# ============================
#   تعطيل مستخدم
# ============================
@bp.route("/disable/<int:id>", methods=["POST"])
@login_required
@permission_required("users.edit")
def disable(id):
    user = get_user(id)

    if getattr(user, "is_owner", False):
        flash("لا يمكن تعطيل مالك النظام", "error")
        return redirect(url_for("users.index"))

    disable_user(id)
    flash("تم تعطيل المستخدم", "success")
    return redirect(url_for("users.index"))


# ============================
#   تفعيل مستخدم
# ============================
@bp.route("/activate/<int:id>", methods=["POST"])
@login_required
@permission_required("users.edit")
def activate(id):
    try:
        activate_user(id)
        flash("تم تفعيل المستخدم", "success")
    except ValueError as error:
        if str(error) != "tenant_user_limit_reached":
            raise
        flash("وصلت الشركة إلى الحد الأقصى للمستخدمين في باقتها.", "error")
    return redirect(url_for("users.index"))


# ============================
#   حذف مستخدم
# ============================
@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("users.delete")
def delete(id):
    user = get_user(id)

    if getattr(user, "is_owner", False):
        flash("لا يمكن حذف مالك النظام", "error")
        return redirect(url_for("users.index"))

    delete_user(id)
    flash("تم حذف المستخدم", "success")
    return redirect(url_for("users.index"))


# ============================
#   إنهاء كل الجلسات لمخدم معيّن
# ============================
@bp.route("/terminate_sessions/<int:id>", methods=["POST"])
@login_required
@permission_required("users.terminate_sessions")
def terminate_sessions(id):
    user = get_user(id)

    if getattr(user, "is_owner", False):
        flash("لا يمكن إنهاء جلسات مالك النظام", "error")
        return redirect(url_for("users.index"))

    terminate_user_sessions(id)

    flash("تم إنهاء كل الجلسات النشطة لهذا المستخدم", "success")
    return redirect(url_for("users.index"))


# ============================
#   قالب مودال الصلاحيات
# ============================
@bp.route("/user_permissions_modal.html")
@login_required
@permission_required("users.edit")
def user_permissions_modal():
    return render_template("users/user_permissions_modal.html")


# ============================
#   API: جلب كل جلسات المستخدم (نشطة + منتهية)
# ============================
@bp.route("/sessions/<int:id>")
@login_required
@permission_required("users.view")
def list_sessions(id):
    user = get_user(id)
    if not user:
        return {"error": "User not found"}, 404

    from rbac.models.sessions import Session

    sessions = (
        Session.query
        .filter_by(user_id=id)
        .order_by(Session.login_at.desc())
        .all()
    )

    result = []
    for s in sessions:

        device_info = {
            "device_model": request.headers.get("Sec-CH-UA-Model"),
            "device_platform": request.headers.get("Sec-CH-UA-Platform"),
            "device_platform_version": request.headers.get("Sec-CH-UA-Platform-Version"),
            "device_mobile": request.headers.get("Sec-CH-UA-Mobile"),
            "browser_full": request.headers.get("Sec-CH-UA"),
        }

        result.append({
            "id": s.id,
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "session_type": s.session_type,
            "device_model": device_info["device_model"],
            "device_platform": device_info["device_platform"],
            "device_platform_version": device_info["device_platform_version"],
            "device_mobile": device_info["device_mobile"],
            "browser_full": device_info["browser_full"],
            "login_at": s.login_at.strftime("%Y-%m-%d %H:%M") if s.login_at else None,
            "last_activity_at": s.last_activity_at.strftime("%Y-%m-%d %H:%M") if s.last_activity_at else None,
            "logout_at": s.logout_at.strftime("%Y-%m-%d %H:%M") if s.logout_at else None,
            "is_active": s.is_active,
            "hijack_detected": s.hijack_detected,
            "rotation_required": s.rotation_required,
        })

    return result, 200


# ============================
#   API: طرد جلسة واحدة
# ============================
@bp.route("/sessions/terminate/<int:session_id>", methods=["POST"])
@login_required
@permission_required("users.terminate_sessions")
def terminate_single_session(session_id):
    from rbac.services.session_service import terminate_session

    try:
        terminate_session(session_id)
        return {"status": "ok"}, 200
    except Exception:
        return {"error": "Failed to terminate session"}, 500


# ============================
#   API: طرد كل الجلسات (للمودال)
# ============================
@bp.route("/sessions/terminate_all/<int:id>", methods=["POST"])
@login_required
@permission_required("users.terminate_sessions")
def terminate_all_sessions_api(id):
    user = get_user(id)

    if getattr(user, "is_owner", False):
        return {"error": "Cannot terminate Owner sessions"}, 403

    from rbac.services.session_service import terminate_sessions
    terminate_sessions(id)

    return {"status": "ok"}, 200
