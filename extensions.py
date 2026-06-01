from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate

db = SQLAlchemy()
migrate = Migrate()

login_manager = LoginManager()
login_manager.session_protection = None

socketio = None

# ============================================================
# RBAC (معطّل مؤقتًا)
# ============================================================
def init_context_processors(app):
    def can(permission_code):
        return True

    @app.context_processor
    def inject_permissions():
        return dict(can=can)