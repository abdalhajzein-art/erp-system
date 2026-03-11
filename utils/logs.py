from extensions import db
from models.logs import Log
from flask_login import current_user
from datetime import datetime
from functools import wraps


def add_log(action, details=None):
    try:
        user_id = current_user.id if current_user.is_authenticated else None

        log = Log(
            action=action,
            user_id=user_id,
            details=details,
            created_at=datetime.utcnow()
        )

        db.session.add(log)
        db.session.commit()

    except Exception as e:
        print("Log Error:", e)


def log_create(model_name, record_id):
    add_log(f"CREATE_{model_name}", f"ID: {record_id}")


def log_update(model_name, record_id):
    add_log(f"UPDATE_{model_name}", f"ID: {record_id}")


def log_delete(model_name, record_id):
    add_log(f"DELETE_{model_name}", f"ID: {record_id}")


def track(action):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            add_log(action)
            return func(*args, **kwargs)
        return wrapper
    return decorator