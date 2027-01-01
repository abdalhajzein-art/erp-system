"""Create or reset a real system-owner account from environment variables."""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

from app import create_app
from extensions import db
from rbac.models.users import User


email = (os.getenv("SYS_OWNER_EMAIL") or "").strip().lower()
password = os.getenv("SYS_OWNER_PASSWORD") or ""
username = (os.getenv("SYS_OWNER_USERNAME") or "owner").strip()

if not email or len(password) < 12:
    print("Set SYS_OWNER_EMAIL and a SYS_OWNER_PASSWORD of at least 12 characters.")
    raise SystemExit(1)

app = create_app()
with app.app_context():
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(
            username=username,
            email=email,
            is_active=True,
            is_owner=True,
            tenant_id=None,
        )
        db.session.add(user)
    user.username = username
    user.email = email
    user.is_owner = True
    user.tenant_id = None
    user.is_active = True
    user.is_suspended = False
    user.suspended_until = None
    user.failed_attempts = 0
    user.set_password(password)
    db.session.commit()
    print(f"System owner credentials updated for {email}")
