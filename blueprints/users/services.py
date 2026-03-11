from extensions import db
from models.users import User
from models.roles import Role
from models.userroles import UserRole
from werkzeug.security import generate_password_hash
import hashlib


# ============================
# HELPERS
# ============================
def user_to_dict(u):
    return {
        "id": u.id,
        "name": u.name,
        "email": u.email,
        "is_active": u.is_active,
        "role": get_user_role(u.id)
    }


def role_to_dict(r):
    return {
        "id": r.id,
        "name": r.name,
        "description": r.description
    }


def list_users():
    users = User.query.all()
    return [user_to_dict(u) for u in users]


def get_user(user_id):
    u = User.query.get_or_404(user_id)
    return user_to_dict(u)


def get_user_role(user_id):
    role = UserRole.query.filter_by(user_id=user_id).first()
    return role.role_id if role else None


def list_roles():
    roles = Role.query.all()
    return [role_to_dict(r) for r in roles]


# ============================
# CREATE USER
# ============================
def create_user(data):
    name = data.get("name")
    email = data.get("email") or None
    raw_password = data.get("password")
    role_id = data.get("role_id")

    if not name or not raw_password:
        raise ValueError("missing_fields")

    # منع تكرار الاسم
    if User.query.filter_by(name=name).first():
        raise ValueError("name_exists")

    # منع تكرار البريد (إذا موجود)
    if email and User.query.filter_by(email=email).first():
        raise ValueError("email_exists")

    # بصمة كلمة المرور
    fingerprint = hashlib.sha256(raw_password.encode()).hexdigest()

    # منع تكرار كلمة المرور
    if User.query.filter_by(password_fingerprint=fingerprint).first():
        raise ValueError("password_exists")

    user = User(
        name=name,
        email=email,
        password=generate_password_hash(raw_password),
        password_fingerprint=fingerprint,
        is_active=True
    )
    db.session.add(user)
    db.session.commit()

    if role_id:
        db.session.add(UserRole(user_id=user.id, role_id=role_id))
        db.session.commit()

    return user.id


# ============================
# UPDATE USER
# ============================
def update_user(user_id, data):
    user = User.query.get_or_404(user_id)

    new_name = data.get("name", user.name)
    new_email = data.get("email", user.email)
    raw_password = data.get("password")

    # منع تكرار الاسم
    if User.query.filter(User.id != user_id, User.name == new_name).first():
        raise ValueError("name_exists")

    # منع تكرار البريد
    if new_email and User.query.filter(User.id != user_id, User.email == new_email).first():
        raise ValueError("email_exists")

    user.name = new_name
    user.email = new_email

    if raw_password:
        fingerprint = hashlib.sha256(raw_password.encode()).hexdigest()

        # منع تكرار كلمة المرور
        if User.query.filter(User.id != user_id, User.password_fingerprint == fingerprint).first():
            raise ValueError("password_exists")

        user.password = generate_password_hash(raw_password)
        user.password_fingerprint = fingerprint

    role_id = data.get("role_id")
    if role_id:
        UserRole.query.filter_by(user_id=user_id).delete()
        db.session.add(UserRole(user_id=user_id, role_id=role_id))

    db.session.commit()
    return True


# ============================
# OTHER ACTIONS
# ============================
def update_user_role(user_id, role_id):
    UserRole.query.filter_by(user_id=user_id).delete()
    db.session.add(UserRole(user_id=user_id, role_id=role_id))
    db.session.commit()
    return True


def disable_user(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = False
    db.session.commit()
    return True


def activate_user(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = True
    db.session.commit()
    return True


def delete_user(user_id):
    UserRole.query.filter_by(user_id=user_id).delete()
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return True