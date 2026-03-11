from extensions import db
from models.roles import Role


# ============================
# LIST
# ============================
def list_roles():
    return Role.query.order_by(Role.id.desc()).all()


# ============================
# GET ONE
# ============================
def get_role(role_id):
    return Role.query.get_or_404(role_id)


# ============================
# CREATE
# ============================
def create_role(data):
    name = data.get("name")
    if not name:
        raise ValueError("name_required")

    role = Role(name=name)
    db.session.add(role)
    db.session.commit()

    return role.id


# ============================
# UPDATE
# ============================
def update_role(role_id, data):
    role = Role.query.get_or_404(role_id)

    name = data.get("name")
    if not name:
        raise ValueError("name_required")

    role.name = name
    db.session.commit()

    return True


# ============================
# DELETE
# ============================
def delete_role(role_id):
    role = Role.query.get_or_404(role_id)
    db.session.delete(role)
    db.session.commit()
    return True