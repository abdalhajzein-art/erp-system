from extensions import db
from models.logs import Log
from flask_login import current_user
from flask import request
from datetime import datetime
from functools import wraps


# ============================================================
#   Core Logger
# ============================================================

def add_log(
    event_type,
    action,
    message=None,
    entity=None,
    entity_id=None,
    raw_data=None,
    tenant_id=None
):
    """
    يسجّل حدث تدقيق (Audit Log)
    """

    try:
        user_id = current_user.id if current_user.is_authenticated else None

        log = Log(
            event_type=event_type,
            action=action,
            message=message,
            user_id=user_id,
            entity=entity,
            entity_id=entity_id,
            raw_data=raw_data,

            # request metadata
            ip=request.remote_addr if request else None,
            user_agent=request.headers.get("User-Agent") if request else None,
            endpoint=request.path if request else None,
            method=request.method if request else None,

            tenant_id=tenant_id,
            created_at=datetime.utcnow()
        )

        db.session.add(log)
        db.session.commit()

    except Exception as e:
        print("❌ Log Error:", e)


# ============================================================
#   CRUD Helpers
# ============================================================

def log_create(entity, entity_id, message=None):
    add_log(
        event_type="crud",
        action="CREATE",
        message=message,
        entity=entity,
        entity_id=entity_id
    )


def log_update(entity, entity_id, message=None):
    add_log(
        event_type="crud",
        action="UPDATE",
        message=message,
        entity=entity,
        entity_id=entity_id
    )


def log_delete(entity, entity_id, message=None):
    add_log(
        event_type="crud",
        action="DELETE",
        message=message,
        entity=entity,
        entity_id=entity_id
    )


# ============================================================
#   System Logs
# ============================================================

def log_system(action, message=None):
    add_log(
        event_type="system",
        action=action,
        message=message
    )


# ============================================================
#   Security Logs
# ============================================================

def log_security(action, message=None, entity=None, entity_id=None):
    add_log(
        event_type="security",
        action=action,
        message=message,
        entity=entity,
        entity_id=entity_id
    )


# ============================================================
#   Business Logs
# ============================================================

def log_business(action, entity, entity_id, message=None):
    add_log(
        event_type="business",
        action=action,
        message=message,
        entity=entity,
        entity_id=entity_id
    )


# ============================================================
#   Decorator for Auto Logging
# ============================================================

def track(event_type, action, entity=None):
    """
    Decorator لتسجيل حدث تلقائيًا عند استدعاء دالة.
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)

            # لو فيه entity_id في kwargs
            entity_id = kwargs.get("id") or kwargs.get("entity_id")

            add_log(
                event_type=event_type,
                action=action,
                entity=entity,
                entity_id=entity_id
            )

            return result

        return wrapper

    return decorator