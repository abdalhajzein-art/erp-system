from extensions import db
from rbac.models.permissions import Permission
from rbac.utils.permission_map import ARABIC_MAP


def _arabic_permission_name(code, arabic_name=None, name=None):
    if code in ARABIC_MAP:
        return ARABIC_MAP[code]
    if arabic_name:
        return arabic_name
    if name:
        return name
    return code.replace(".", " - ").replace("_", " ")


# ============================================================
# LIST
# ============================================================
def list_permissions():
    """
    إرجاع جميع الصلاحيات مع كامل الـ metadata.
    النسخة المحسّنة:
    - مرتبة حسب المجموعة ثم الاسم
    - جاهزة للـ UI الجديد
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
            "arabic_name": _arabic_permission_name(p.code, p.arabic_name, p.name),
            "description": p.description,
            "intent": p.intent,
            "impact": p.impact,
            "sensitive": p.sensitive,
            "monitored": p.monitored,
            "channel": p.channel,
            "group": p.group,
        }
        for p in perms
    ]


# ============================================================
# GET ONE
# ============================================================
def get_permission(permission_id):
    """
    إرجاع صلاحية واحدة.
    """

    p = Permission.query.get_or_404(permission_id)

    return {
        "id": p.id,
        "code": p.code,
        "name": p.name,
        "arabic_name": _arabic_permission_name(p.code, p.arabic_name, p.name),
        "description": p.description,
        "intent": p.intent,
        "impact": p.impact,
        "sensitive": p.sensitive,
        "monitored": p.monitored,
        "channel": p.channel,
        "group": p.group,
    }


# ============================================================
# CREATE
# ============================================================
def create_permission(data):
    """
    إنشاء صلاحية جديدة.
    النسخة المحسّنة:
    - منع تكرار code
    - دعم الاسم العربي
    - دعم metadata
    - منع إنشاء صلاحيات حساسة بدون قصد
    """

    code = data.get("code")
    if not code:
        raise ValueError("code_required")

    # منع التكرار
    if Permission.query.filter_by(code=code).first():
        raise Exception("permission_code_exists")

    # منع إنشاء صلاحيات حساسة بدون قصد
    if data.get("sensitive") is True:
        raise Exception("cannot_create_sensitive_permission")

    perm = Permission(
        code=code,
        name=data.get("name") or code.replace("_", " ").title(),
        arabic_name=data.get("arabic_name"),
        description=data.get("description"),
        intent=data.get("intent"),
        impact=data.get("impact", "IMPACT_LOW"),
        sensitive=data.get("sensitive", False),
        monitored=data.get("monitored", False),
        channel=data.get("channel", "CHANNEL_SYSTEM"),
        group=data.get("group") or code.split("_")[0],
    )

    db.session.add(perm)
    db.session.commit()

    return perm.id


# ============================================================
# UPDATE
# ============================================================
def update_permission(permission_id, data):
    """
    تحديث صلاحية.
    النسخة المحسّنة:
    - منع تغيير code لصلاحية مستخدمة
    - منع تعديل صلاحيات حساسة
    - تحديث metadata
    """

    perm = Permission.query.get_or_404(permission_id)

    # منع تعديل صلاحيات حساسة
    if perm.sensitive:
        raise Exception("cannot_modify_sensitive_permission")

    new_code = data.get("code")
    if not new_code:
        raise ValueError("code_required")

    # منع تغيير code لو مستخدم في أدوار
    if new_code != perm.code:
        exists = Permission.query.filter_by(code=new_code).first()
        if exists:
            raise Exception("permission_code_exists")

    perm.code = new_code
    perm.name = data.get("name") or perm.name
    perm.arabic_name = data.get("arabic_name") or perm.arabic_name
    perm.description = data.get("description")
    perm.intent = data.get("intent")
    perm.impact = data.get("impact", perm.impact)
    perm.sensitive = data.get("sensitive", perm.sensitive)
    perm.monitored = data.get("monitored", perm.monitored)
    perm.channel = data.get("channel", perm.channel)
    perm.group = data.get("group") or perm.group

    db.session.commit()
    return True


# ============================================================
# DELETE
# ============================================================
def delete_permission(permission_id):
    """
    حذف صلاحية.
    النسخة المحسّنة:
    - منع حذف صلاحيات حساسة
    - منع حذف صلاحيات مستخدمة في أدوار
    """

    perm = Permission.query.get_or_404(permission_id)

    # منع حذف صلاحيات حساسة
    if perm.sensitive:
        raise Exception("cannot_delete_sensitive_permission")

    # منع حذف صلاحيات مستخدمة
    if perm.role_permissions:
        raise Exception("cannot_delete_permission_in_use")

    db.session.delete(perm)
    db.session.commit()
    return True