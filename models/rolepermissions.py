from extensions import db

class RolePermission(db.Model):
    __tablename__ = "role_permissions"

    id = db.Column(db.Integer, primary_key=True)

    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)
    permission_id = db.Column(db.Integer, db.ForeignKey("permissions.id"), nullable=False)

    role = db.relationship(
        "Role",
        backref=db.backref("role_permissions", cascade="all, delete-orphan")
    )

    permission = db.relationship(
        "Permission",
        backref=db.backref("permission_roles", cascade="all, delete-orphan")
    )