from extensions import db
from rbac.models.roles import Role
from rbac.models.userroles import UserRole
from rbac.models.rolepermissions import RolePermission


# ============================================================
# LIST ROLES (excluding Owner)
# ============================================================
def _count(rel):
    """عدّ عناصر علاقة سواء كانت ديناميكية (query) أو قائمة محمّلة."""
    if isinstance(rel, (list, tuple, set)):
        return len(rel)
    return rel.count()


def list_roles():
    """
    إرجاع جميع الأدوار (بدون Owner)
    النسخة المحسّنة:
    - إضافة عدد الصلاحيات
    - جاهزة للـ UI الجديد
    """

    roles = (
        Role.query
        .filter(Role.name != Role.OWNER_ROLE_NAME)
        .order_by(Role.id.desc())
        .all()
    )

    return [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
            "permissions_count": _count(r.role_permissions),
            "users_count": _count(r.users),
            "is_protected": r.name == Role.OWNER_ROLE_NAME,
        }
        for r in roles
    ]


# ============================================================
# GET ROLE (safe)
# ============================================================
def get_role(role_id):
    """
    إرجاع بيانات الدور (بدون Owner)
    """

    role = Role.query.get_or_404(role_id)

    if role.name == Role.OWNER_ROLE_NAME:
        raise Exception("لا يمكن عرض أو تعديل دور مالك النظام")

    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
        "permissions": [rp.permission_id for rp in role.role_permissions],
    }


# ============================================================
# CREATE ROLE
# ============================================================
def create_role(data):
    """
    إنشاء دور جديد.
    النسخة المحسّنة:
    - منع تكرار الأسماء
    - منع إنشاء Owner
    """

    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()

    if not name:
        raise ValueError("name_required")

    # منع إنشاء Owner
    if name.lower() == Role.OWNER_ROLE_NAME.lower():
        raise ValueError("invalid_role_name")

    # منع تكرار الأسماء
    if Role.query.filter_by(name=name).first():
        raise ValueError("اسم الدور موجود مسبقًا")

    role = Role(name=name, description=description)
    db.session.add(role)
    db.session.commit()

    return role.id


# ============================================================
# UPDATE ROLE
# ============================================================
def update_role(role_id, data):
    """
    تعديل دور.
    النسخة المحسّنة:
    - منع تعديل Owner
    - منع تغيير الاسم إلى Owner
    - منع تكرار الأسماء
    """

    role = Role.query.get_or_404(role_id)

    if role.name == Role.OWNER_ROLE_NAME:
        raise Exception("لا يمكن تعديل دور مالك النظام")

    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()

    if not name:
        raise ValueError("name_required")

    # منع تغيير الاسم إلى Owner
    if name.lower() == Role.OWNER_ROLE_NAME.lower():
        raise ValueError("invalid_role_name")

    # منع تكرار الأسماء
    if Role.query.filter(Role.id != role_id, Role.name == name).first():
        raise ValueError("اسم الدور موجود مسبقًا")

    role.name = name
    role.description = description
    db.session.commit()

    return True


# ============================================================
# DELETE ROLE
# ============================================================
def delete_role(role_id):
    """
    حذف دور.
    النسخة المحسّنة:
    - منع حذف Owner
    - منع حذف الأدوار الأساسية
    - منع حذف دور مستخدم
    - منع حذف دور مرتبط بصلاحيات
    """

    role = Role.query.get_or_404(role_id)

    # منع حذف Owner
    if role.name == Role.OWNER_ROLE_NAME:
        raise Exception("لا يمكن حذف دور مالك النظام")

    # منع حذف الأدوار الأساسية
    if role.name in ["Admin", "Manager", "Employee", "Viewer"]:
        raise Exception("لا يمكن حذف الأدوار الأساسية للنظام")

    # منع حذف دور مستخدم
    if UserRole.query.filter_by(role_id=role_id).first():
        raise Exception("لا يمكن حذف دور مرتبط بمستخدمين")

    # منع حذف دور مرتبط بصلاحيات
    if RolePermission.query.filter_by(role_id=role_id).first():
        raise Exception("لا يمكن حذف دور مرتبط بصلاحيات — احذف الصلاحيات أولًا")

    db.session.delete(role)
    db.session.commit()
    return True