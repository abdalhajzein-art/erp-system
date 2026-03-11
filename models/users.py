from extensions import db
from flask_login import UserMixin

class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)

    # الإيميل اختياري
    email = db.Column(db.String(120), unique=True, nullable=True)

    # بصمة كلمة المرور (لمنع التكرار بين المستخدمين)
    password_fingerprint = db.Column(db.String(64), nullable=True)

    password = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    # علاقة الأدوار
    roles = db.relationship(
        "Role",
        secondary="user_roles",
        backref="users"
    )

    def __repr__(self):
        return f"<User {self.name}>"

from extensions import login_manager

@login_manager.user_loader
def load_user(user_id):
    from models.users import User
    return User.query.get(int(user_id))