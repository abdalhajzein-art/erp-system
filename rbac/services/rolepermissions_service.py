from extensions import db
from rbac.models.rolepermissions import RolePermission
from rbac.models.roles import Role
from rbac.models.permissions import Permission
from rbac.utils.permission_map import ARABIC_MAP


def _permission_arabic_name(permission):
    if permission.code in ARABIC_MAP:
        return ARABIC_MAP[permission.code]
    return permission.arabic_name or permission.name or permission.code


# ============================================================
# LIST ROLES (excluding Owner)
# ============================================================
def list_roles():
    """
    يرجع قائمة الأدوار (بدون المالك).
    مناسب للواجهة الجديدة.
    """
    roles = Role.query.filter(Role.name != Role.OWNER_ROLE_NAME).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
            "permissions_count": (len(r.role_permissions) if isinstance(r.role_permissions, (list, tuple)) else r.role_permissions.count()),
            "is_protected": r.name == Role.OWNER_ROLE_NAME,
        }
        for r in roles
    ]


# ============================================================
# GET ROLE (safe)
# ============================================================
def get_role(role_id):
    """
    يرجع معلومات الدور مع حماية دور المالك.
    """
    role = Role.query.get_or_404(role_id)

    if role.name == Role.OWNER_ROLE_NAME:
        raise Exception("لا يمكن تعديل صلاحيات مالك النظام")

    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
    }


# ============================================================
# LIST PERMISSIONS (محسّنة)
# ============================================================
def list_permissions():
    """
    يرجع كل الصلاحيات مع دعم الاسم العربي والتصنيف.
    مناسب للمودال الجديد.
    """
    perms = (
        Permission.query
        .order_by(Permission.group.asc(), Permission.code.asc())
        .all()
    )

    return [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "arabic_name": _permission_arabic_name(p),
            "description": p.description,
            "group": p.group,
            "intent": p.intent,
            "impact": p.impact,
            "sensitive": p.sensitive,
            "monitored": p.monitored,
            "channel": p.channel,
        }
        for p in perms
    ]


# ============================================================
# GET CURRENT PERMISSIONS FOR ROLE (محسّن + عربي)
# ============================================================
def get_role_permissions(role_id):
    """
    يرجع صلاحيات الدور كاملة مع الاسم العربي.
    هذا ما يجعل تبويب "صلاحيات الدور" يظهر عربي.
    """
    rps = RolePermission.query.filter_by(role_id=role_id).all()
    perm_ids = [rp.permission_id for rp in rps]

    perms = Permission.query.filter(Permission.id.in_(perm_ids)).all()

    return [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "arabic_name": p.arabic_name,
            "description": p.description,
            "group": p.group,
        }
        for p in perms
    ]


# ============================================================
# ASSIGN PERMISSIONS TO ROLE (محسّنة)
# ============================================================
def assign_permissions(role_id, permission_ids):
    """
    يعيد تعيين صلاحيات الدور بالكامل.
    النسخة المحسّنة:
    - تنظيف الإدخال
    - منع الصلاحيات الحساسة
    - حماية دور المالك
    - منع تكرار الصلاحيات
    """

    role = Role.query.get_or_404(role_id)

    if role.name == Role.OWNER_ROLE_NAME:
        raise Exception("لا يمكن تعديل صلاحيات مالك النظام")

    # تنظيف الإدخال
    cleaned_ids = []
    for pid in permission_ids:
        try:
            cleaned_ids.append(int(pid))
        except Exception:
            continue

    cleaned_ids = list(set(cleaned_ids))  # منع التكرار

    # جلب الصلاحيات الصحيحة
    valid_permissions = Permission.query.filter(
        Permission.id.in_(cleaned_ids)
    ).all()

    # منع الصلاحيات الحساسة
    for p in valid_permissions:
        if p.sensitive:
            raise Exception(f"لا يمكن منح الصلاحية الحساسة: {p.code}")

    # حذف القديم
    RolePermission.query.filter_by(role_id=role_id).delete()

    # إضافة الجديد
    for p in valid_permissions:
        db.session.add(RolePermission(role_id=role_id, permission_id=p.id))

    db.session.commit()
    return True


# ============================================================
# RESET ROLE PERMISSIONS TO DEFAULT (محسّنة)
# ============================================================
def reset_role_permissions_to_default(role_id):
    """
    يعيد صلاحيات الدور للوضع الافتراضي.
    النسخة المحسّنة:
    - حماية دور المالك
    - قواعد واضحة حسب اسم الدور
    """

    role = Role.query.get_or_404(role_id)

    if role.name == Role.OWNER_ROLE_NAME:
        raise Exception("لا يمكن إعادة تعيين صلاحيات مالك النظام")

    # حذف القديم
    RolePermission.query.filter_by(role_id=role_id).delete()

    # قواعد افتراضية
    if role.name == "Admin":
        allowed = Permission.query.all()

    elif role.name == "Manager":
        allowed = Permission.query.filter(
            ~Permission.code.like("USERS_%"),
            ~Permission.code.like("ROLES_%"),
            ~Permission.code.like("ROLEPERMISSIONS_%"),
            ~Permission.code.like("PERMISSIONS_%"),
            ~Permission.code.like("SETTINGS_%"),
            ~Permission.code.like("USERROLES_%"),
        ).all()

    elif role.name == "Employee":
        allowed = Permission.query.filter(
            Permission.code.like("%VIEW")
            | Permission.code.like("%ADD")
            | Permission.code.like("%EDIT")
            | Permission.code.like("SALES_%")
            | Permission.code.like("PURCHASE_%")
            | Permission.code.like("ITEMS_%")
            | Permission.code.like("EXPENSES_%")
            | Permission.code.like("STOCK_%")
            | Permission.code.like("WAREHOUSES_%")
        ).all()

        # إزالة DELETE
        allowed = [p for p in allowed if not p.code.endswith("DELETE")]

    elif role.name == "Viewer":
        allowed = Permission.query.filter(
            Permission.code.like("%VIEW")
        ).all()

    else:
        allowed = []

    # إضافة الجديد
    for p in allowed:
        db.session.add(RolePermission(role_id=role_id, permission_id=p.id))

    db.session.commit()
    return True