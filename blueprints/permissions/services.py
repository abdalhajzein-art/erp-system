from extensions import db
from models.permissions import Permission


# ============================
# LIST
# ============================
def list_permissions():
    return Permission.query.order_by(Permission.id.desc()).all()


# ============================
# GET ONE
# ============================
def get_permission(permission_id):
    return Permission.query.get_or_404(permission_id)


# ============================
# CREATE
# ============================
def create_permission(data):
    code = data.get("code")
    description = data.get("description")

    if not code:
        raise ValueError("code_required")

    perm = Permission(code=code, description=description)
    db.session.add(perm)
    db.session.commit()

    return perm.id


# ============================
# UPDATE
# ============================
def update_permission(permission_id, data):
    perm = Permission.query.get_or_404(permission_id)

    code = data.get("code")
    if not code:
        raise ValueError("code_required")

    perm.code = code
    perm.description = data.get("description")
    db.session.commit()

    return True


# ============================
# DELETE
# ============================
def delete_permission(permission_id):
    perm = Permission.query.get_or_404(permission_id)
    db.session.delete(perm)
    db.session.commit()
    return True