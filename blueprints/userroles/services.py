from extensions import db
from models.userroles import UserRole
from models.users import User
from models.roles import Role


# ============================
# LIST USERS
# ============================
def list_users():
    return User.query.all()


# ============================
# GET USER
# ============================
def get_user(user_id):
    return User.query.get_or_404(user_id)


# ============================
# LIST ROLES
# ============================
def list_roles():
    return Role.query.all()


# ============================
# GET CURRENT ROLES FOR USER
# ============================
def get_user_roles(user_id):
    return [
        ur.role_id
        for ur in UserRole.query.filter_by(user_id=user_id).all()
    ]


# ============================
# ASSIGN ROLES TO USER
# ============================
def assign_roles(user_id, role_ids):
    # حذف القديم
    UserRole.query.filter_by(user_id=user_id).delete()

    # إضافة الجديد
    for role_id in role_ids:
        db.session.add(UserRole(user_id=user_id, role_id=int(role_id)))

    db.session.commit()
    return True