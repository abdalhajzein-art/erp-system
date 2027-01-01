from extensions import db
from rbac.models.users import User
from rbac.models.roles import Role
from rbac.models.userroles import UserRole
from flask_login import current_user
import hashlib
from modules.billing.entitlements import ensure_user_capacity


# ============================
# HELPERS
# ============================
def user_to_dict(u):
    role_id = get_user_role(u.id)
    role_name = None

    if role_id:
        r = Role.query.get(role_id)
        role_name = r.name if r else None

    # 🌟 معالجة ذكية لحقل الاسم: تفادي ظهور None أو Null نهائياً في الواجهات والـ JSON
    db_name = getattr(u, "name", None)
    if not db_name:
        is_owner_flag = getattr(u, "is_owner", False) or (u.email and "owner" in u.email.lower())
        if is_owner_flag:
            display_name = "مالك الشركة"
        elif u.email:
            display_name = u.email.split('@')[0]
        else:
            display_name = u.username
    else:
        display_name = db_name

    return {
        "id": u.id,
        "username": u.username,
        "name": display_name,  # 🌟 تأمين حقل الاسم هنا ليعمل في القاموس بشكل سليم
        "email": u.email,
        "is_active": u.is_active,
        "role_id": role_id,
        "role_name": role_name
    }


def role_to_dict(r):
    return {
        "id": r.id,
        "name": r.name,
        "description": r.description
    }


# ============================
# LIST USERS
# ============================
def list_users():
    tenant_id = current_user.tenant_id

    if tenant_id is None:
        return []

    users = User.query.filter_by(tenant_id=tenant_id).all()
    return [user_to_dict(u) for u in users]


# ============================
# GET USER
# ============================
def get_user(user_id):
    # نرجع الكائن مباشرة مع تأمين الخصائص ديناميكياً إذا دعت الحاجة في مكان آخر
    return User.query.get_or_404(user_id)


def get_user_role(user_id):
    user = User.query.get(user_id)
    if not user:
        return None

    user_roles = UserRole.query.filter_by(user_id=user_id).all()
    if not user_roles:
        return None

    valid_roles = []
    for ur in user_roles:
        role = Role.query.get(ur.role_id)
        if role and role.tenant_id == user.tenant_id:
            valid_roles.append(role)

    if not valid_roles:
        return None

    for r in valid_roles:
        if r.name == "Owner":
            return r.id

    valid_roles.sort(key=lambda r: r.id)
    return valid_roles[0].id


# ============================
# CREATE USER
# ============================
def create_user(data):
    username = data.get("username")
    name = data.get("name") or username  # تأمين حفظ الاسم عند الإضافة
    email = data.get("email")
    raw_password = data.get("password")
    role_id = data.get("role_id")

    if email is not None and email.strip() == "":
        email = None

    if not username or not raw_password:
        raise ValueError("missing_fields")

    if User.query.filter_by(username=username).first():
        raise ValueError("username_exists")

    if email is not None and User.query.filter_by(email=email).first():
        raise ValueError("email_exists")

    fingerprint = hashlib.sha256(raw_password.encode()).hexdigest()

    if User.query.filter_by(password_fingerprint=fingerprint).first():
        raise ValueError("password_exists")

    if role_id is not None and str(role_id) == "1":
        raise ValueError("invalid_role")

    tenant_id = getattr(current_user, "tenant_id", None)
    if tenant_id is None:
        raise ValueError("tenant_required")
    ensure_user_capacity(tenant_id)

    user = User(
        username=username,
        name=name,  # حفظ حقل الاسم في قاعدة البيانات
        email=email,
        password_fingerprint=fingerprint,
        is_active=True,
        is_owner=False,
        tenant_id=tenant_id
    )
    user.set_password(raw_password)

    db.session.add(user)
    db.session.flush()

    if data.get("force_owner"):
        role_id = None

    if role_id:
        db.session.add(UserRole(user_id=user.id, role_id=role_id))

    db.session.commit()
    return user.id


# ============================
# UPDATE USER
# ============================
def update_user(user_id, data):
    user = User.query.get_or_404(user_id)

    new_username = data.get("username", user.username)
    new_name = data.get("name", getattr(user, "name", new_username))
    new_email = data.get("email", user.email)
    raw_password = data.get("password")

    if new_email is not None and isinstance(new_email, str) and new_email.strip() == "":
        new_email = None

    if User.query.filter(User.id != user_id, User.username == new_username).first():
        raise ValueError("username_exists")

    if new_email is not None and User.query.filter(
        User.id != user_id,
        User.email == new_email
    ).first():
        raise ValueError("email_exists")

    user.username = new_username
    if hasattr(user, "name"):
        user.name = new_name
    user.email = new_email

    if raw_password:
        fingerprint = hashlib.sha256(raw_password.encode()).hexdigest()

        if User.query.filter(
            User.id != user_id,
            User.password_fingerprint == fingerprint
        ).first():
            raise ValueError("password_exists")

        user.set_password(raw_password)
        user.password_fingerprint = fingerprint

    current_role = get_user_role(user_id)
    role_id = data.get("role_id")

    if not role_id:
        role_id = current_role

    if user.is_owner:
        role_id = None
    else:
        if role_id is not None and str(role_id) == "1":
            raise ValueError("invalid_role")

    if role_id is not None and str(role_id) != str(current_role):
        for ur in UserRole.query.filter_by(user_id=user_id).all():
            db.session.delete(ur)

        db.session.add(UserRole(user_id=user_id, role_id=role_id))

    db.session.commit()
    return True


# ============================
# UPDATE USER ROLE
# ============================
def update_user_role(user_id, role_id):
    user = User.query.get_or_404(user_id)

    if user.is_owner:
        raise Exception("لا يمكن تغيير دور مالك النظام")

    if role_id is not None and str(role_id) == "1":
        raise Exception("لا يمكن تعيين دور مالك النظام لأي مستخدم")

    current_role = get_user_role(user_id)

    if str(role_id) == str(current_role):
        return True

    for ur in UserRole.query.filter_by(user_id=user_id).all():
        db.session.delete(ur)

    db.session.add(UserRole(user_id=user_id, role_id=role_id))
    db.session.commit()
    return True


# ============================
# DISABLE / ACTIVATE / DELETE
# ============================
def disable_user(user_id):
    user = User.query.get_or_404(user_id)

    if user.is_owner:
        raise Exception("لا يمكن تعطيل مالك النظام")

    user.is_active = False
    db.session.commit()
    return True


def activate_user(user_id):
    user = User.query.get_or_404(user_id)
    if not user.is_active and user.tenant_id is not None:
        ensure_user_capacity(user.tenant_id)
    user.is_active = True
    db.session.commit()
    return True


def delete_user(user_id):
    user = User.query.get_or_404(user_id)

    if user.is_owner:
        raise Exception("لا يمكن حذف مالك النظام")

    for ur in UserRole.query.filter_by(user_id=user_id).all():
        db.session.delete(ur)

    db.session.expire(user, ["roles"])

    db.session.delete(user)
    db.session.commit()
    return True
