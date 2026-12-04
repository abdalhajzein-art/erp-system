from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate

db = SQLAlchemy()
migrate = Migrate()

login_manager = LoginManager()
login_manager.session_protection = None

# ============================================================
#   ملاحظة:
#   دالة can() الحقيقية تُسجَّل من rbac.middleware.access_control
#   داخل create_app (انظر app.py). لا تسجّل أي بديل هنا.
# ============================================================
