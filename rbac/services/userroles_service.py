from extensions import db
from rbac.models.userroles import UserRole
from rbac.models.users import User
from rbac.models.roles import Role


# ============================================================
# LIST USERS
# ============================================================

def list_users():
    """
    يرجع قائمة المستخدمين مع دورهم الحالي.
    النسخة المحسّنة:
    - منع تعدد الأدوار
    - تجهيز للواجهة الجديدة (مودال إدارة الصلاحيات)
    """

    users = User.query.order_by(User.id.desc()).all()

    return [
        {
            "id": u.id,
            "name": u.username or u.email,
            "email": u.email,
            "is_active": u.is_active,
            "is_owner": u.is_owner,
            "role": u.roles[0].name if u.roles else None,
            "role_id": u.roles[0].id if u.roles else None,
        }
        for u in users
    ]


# ============================================================
# GET USER
# ============================================================

def get_user(user_id):
    """
    يرجع بيانات المستخدم مع دوره الوحيد.
    """

    u = User.query.get_or_404(user_id)

    return {
        "id": u.id,
        "name": u.username or u.email,
        "email": u.email,
        "is_active": u.is_active,
        "is_owner": u.is_owner,
        "role": u.roles[0].name if u.roles else None,
        "role_id": u.roles[0].id if u.roles else None,
    }


# ============================================================
# LIST ROLES
# ============================================================

def list_roles():
    """
    يرجع قائمة الأدوار (بدون المالك).
    """

    roles = Role.query.filter(Role.name != Role.OWNER_ROLE_NAME).all()

    return [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
        }
        for r in roles
    ]


# ============================================================
# GET USER ROLES (list)
# ============================================================

def get_user_roles(user_id):
    """
    يرجع ID الدور الوحيد للمستخدم.
    النسخة المحسّنة:
    - منع تعدد الأدوار
    """

    rps = UserRole.query.filter_by(user_id=user_id).all()
    return [rp.role_id for rp in rps]  # نرجع list للتوافق مع الواجهة


# ============================================================
# GET SINGLE ROLE ID (للتوافق مع الـ API الجديد)
# ============================================================

def get_user_role(user_id):
    """
    يرجع ID الدور الوحيد للمستخدم (int أو None)
    """

    roles = get_user_roles(user_id)
    return roles[0] if roles else None


# ============================================================
# ASSIGN ROLE TO USER (محسّنة)
# ============================================================

def assign_roles(user_id, role_ids):
    """
    النسخة المحسّنة:
    - المستخدم = دور واحد فقط
    - حماية دور المالك
    - تنظيف الإدخال
    - منع منح دور المالك
    - منع تعدد الأدوار
    - منع إدخال IDs غير صالحة
    """

    user = User.query.get_or_404(user_id)

    # ------------------------------------------------------------
    # حماية المالك
    # ------------------------------------------------------------
    if user.is_owner:
        raise Exception("لا يمكن تعديل أدوار مالك النظام")

    # ------------------------------------------------------------
    # تنظيف الإدخال
    # ------------------------------------------------------------
    cleaned_ids = []
    for rid in role_ids:
        try:
            cleaned_ids.append(int(rid))
        except Exception:
            continue

    if not cleaned_ids:
        raise Exception("لم يتم اختيار أي دور")

    # ------------------------------------------------------------
    # جلب الأدوار الصحيحة
    # ------------------------------------------------------------
    valid_roles = Role.query.filter(Role.id.in_(cleaned_ids)).all()

    if not valid_roles:
        raise Exception("الأدوار المحددة غير موجودة")

    # ------------------------------------------------------------
    # منع منح دور المالك
    # ------------------------------------------------------------
    for r in valid_roles:
        if r.name == Role.OWNER_ROLE_NAME:
            raise Exception("لا يمكن منح دور مالك النظام لأي مستخدم")

    # ------------------------------------------------------------
    # منع تعدد الأدوار
    # ------------------------------------------------------------
    if len(valid_roles) > 1:
        raise Exception("لا يمكن منح أكثر من دور واحد للمستخدم")

    # ------------------------------------------------------------
    # حذف الدور القديم
    # ------------------------------------------------------------
    UserRole.query.filter_by(user_id=user_id).delete()

    # ------------------------------------------------------------
    # إضافة الدور الجديد
    # ------------------------------------------------------------
    db.session.add(UserRole(user_id=user_id, role_id=valid_roles[0].id))
    db.session.commit()

    return True