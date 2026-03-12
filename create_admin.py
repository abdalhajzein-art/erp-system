from app import app
from extensions import db
from models.users import User

with app.app_context():
    admin = User(
        name="عبد",
        email="abd.alhajzein@gmail.com",
        password="00000",
        is_active=True
    )
    db.session.add(admin)
    db.session.commit()

print("🔥 Admin user created successfully!")