from sqlalchemy import event
from extensions import db
from models.logs import Log
from flask_login import current_user
from datetime import datetime


def _get_user_id():
    try:
        return current_user.id if current_user.is_authenticated else None
    except Exception:
        return None


def _add_log(action, details):
    try:
        log = Log(
            action=action,
            details=details,
            user_id=_get_user_id(),
            created_at=datetime.utcnow()
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        print("AutoLog Error:", e)


# ============================
#   تسجيل الإضافة تلقائيًا
# ============================
@event.listens_for(db.session, "after_flush")
def auto_create_update_delete(session, flush_context):
    for obj in session.new:
        model = obj.__class__.__name__.upper()
        _add_log(f"CREATE_{model}", f"ID: {obj.id}")

    for obj in session.dirty:
        if session.is_modified(obj):
            model = obj.__class__.__name__.upper()
            _add_log(f"UPDATE_{model}", f"ID: {obj.id}")

    for obj in session.deleted:
        model = obj.__class__.__name__.upper()
        _add_log(f"DELETE_{model}", f"ID: {obj.id}")