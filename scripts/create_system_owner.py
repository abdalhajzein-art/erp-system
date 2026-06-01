import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

from app import app
from extensions import db
from rbac.models.users import User

OWNER_USERNAME = "عبد"
OWNER_EMAIL = "abd.alhajzein@gmail.com"
OWNER_PASSWORD = "0000"

with app.app_context():
    user = User.query.filter_by(email=OWNER_EMAIL).first()

    if not user:
        user = User(
            username=OWNER_USERNAME,
            email=OWNER_EMAIL,
            is_active=True,
            is_owner=True,     # ← أهم سطر
            tenant_id=None     # ← SystemOwner ما بينتمي لأي شركة
        )
        user.set_password(OWNER_PASSWORD)
        db.session.add(user)
        db.session.commit()
        print("✔ SystemOwner created")
    else:
        # تأكد أنه SystemOwner
        if not user.is_owner or user.tenant_id is not None:
            user.is_owner = True
            user.tenant_id = None
            db.session.commit()
            print("✔ Fixed: user promoted to SystemOwner")
        else:
            print("ℹ SystemOwner already exists and is correct")