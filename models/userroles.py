from extensions import db

class UserRole(db.Model):
    __tablename__ = "user_roles"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)

    user = db.relationship(
        "User",
        backref=db.backref("user_roles", cascade="all, delete-orphan")
    )

    role = db.relationship(
        "Role",
        backref=db.backref("role_users", cascade="all, delete-orphan")
    )