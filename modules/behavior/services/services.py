from sqlalchemy import desc, func, case
from extensions import db

# === Imports بعد نقل الموديلات ===
from modules.behavior.models.user_behavior_model import UserBehavior
from modules.logs.models.logs_model import Log
from rbac.models.users import User

import json

# ============================================================
#   Helper: Write to Logs Table
# ============================================================

def _write_log(event_type, user_id=None, action=None, message=None,
               entity=None, entity_id=None, ip=None, user_agent=None,
               endpoint=None, method=None, raw_data=None, tenant_id=None):

    log = Log(
        event_type=event_type,
        user_id=user_id,
        action=action,
        message=message,
        entity=entity,
        entity_id=entity_id,
        ip=ip,
        user_agent=user_agent,
        endpoint=endpoint,
        method=method,
        raw_data=raw_data,
        tenant_id=tenant_id
    )

    db.session.add(log)
    db.session.commit()
    return log


# ============================================================
#   تسجيل الأحداث (Access / System / Business)
# ============================================================

def log_access_event(user_id, permission_code, is_allowed, is_sensitive, impact, channel,
                     ip=None, user_agent=None, endpoint=None, method=None, raw_data=None, tenant_id=None):
    """
    يسجّل حدث وصول لصلاحية (allowed/denied)
    """

    # 1) سجل في UserBehavior
    event = UserBehavior(
        event_type="access",
        user_id=user_id,
        permission_code=permission_code,
        is_allowed=is_allowed,
        is_sensitive=is_sensitive,
        impact=impact,
        channel=channel,
        ip=ip,
        user_agent=user_agent,
        endpoint=endpoint,
        method=method,
        raw_data=raw_data,
        tenant_id=tenant_id
    )
    db.session.add(event)
    db.session.commit()

    # 2) سجل في Logs
    _write_log(
        event_type="security" if is_sensitive else "crud",
        user_id=user_id,
        action=f"ACCESS_{'ALLOWED' if is_allowed else 'DENIED'}",
        message=f"Permission: {permission_code} | Impact: {impact}",
        entity="PERMISSION",
        entity_id=None,
        ip=ip,
        user_agent=user_agent,
        endpoint=endpoint,
        method=method,
        raw_data=raw_data,
        tenant_id=tenant_id
    )

    return event


def log_system_event(user_id, action, message=None, ip=None, user_agent=None, tenant_id=None):
    """
    يسجّل حدث نظامي (login, logout, failed login, session rotation...)
    """

    # 1) سجل في UserBehavior
    event = UserBehavior(
        event_type="system",
        user_id=user_id,
        system_action=action,
        system_message=message,
        ip=ip,
        user_agent=user_agent,
        tenant_id=tenant_id
    )
    db.session.add(event)
    db.session.commit()

    # 2) سجل في Logs
    _write_log(
        event_type="system",
        user_id=user_id,
        action=action,
        message=message,
        entity="SYSTEM",
        entity_id=None,
        ip=ip,
        user_agent=user_agent,
        tenant_id=tenant_id
    )

    return event


def log_business_event(user_id, entity, entity_id, action, details=None,
                       ip=None, user_agent=None, tenant_id=None):
    """
    يسجّل حدث تجاري (PO created, Item updated, Customer deleted...)
    """

    # 1) سجل في UserBehavior
    event = UserBehavior(
        event_type="business",
        user_id=user_id,
        entity=entity,
        entity_id=entity_id,
        action=action,
        details=details,
        ip=ip,
        user_agent=user_agent,
        tenant_id=tenant_id
    )
    db.session.add(event)
    db.session.commit()

    # 2) سجل في Logs
    _write_log(
        event_type="business",
        user_id=user_id,
        action=action,
        message=details,
        entity=entity,
        entity_id=entity_id,
        ip=ip,
        user_agent=user_agent,
        tenant_id=tenant_id
    )

    return event


# ============================================================
#   1) أعلى المستخدمين خطورة (Risk Score)
# ============================================================

def get_risky_users(limit=10):
    impact_weight = case(
        (UserBehavior.impact == "IMPACT_CRITICAL", 3),
        (UserBehavior.impact == "IMPACT_HIGH", 1),
        else_=0
    )

    rows = (
        UserBehavior.query
        .filter(UserBehavior.event_type == "access")
        .with_entities(
            UserBehavior.user_id,
            func.sum(
                (UserBehavior.is_allowed == False).cast(db.Integer) * 5 +
                (UserBehavior.is_sensitive == True).cast(db.Integer) * 2 +
                impact_weight
            ).label("risk_score")
        )
        .group_by(UserBehavior.user_id)
        .order_by(desc("risk_score"))
        .limit(limit)
        .all()
    )

    return [
        {
            "user_id": r.user_id,
            "risk_score": int(r.risk_score or 0)
        }
        for r in rows
    ]


# ============================================================
#   2) أكثر الصلاحيات الحساسة استخدامًا
# ============================================================

def get_sensitive_usage(limit=10):
    rows = (
        UserBehavior.query
        .filter(UserBehavior.event_type == "access")
        .filter(UserBehavior.is_sensitive == True)
        .with_entities(
            UserBehavior.permission_code,
            func.count(UserBehavior.id).label("count")
        )
        .group_by(UserBehavior.permission_code)
        .order_by(desc("count"))
        .limit(limit)
        .all()
    )

    return [
        {
            "permission_code": r.permission_code,
            "count": int(r.count or 0)
        }
        for r in rows
    ]


# ============================================================
#   3) محاولات الوصول المرفوضة
# ============================================================

def get_denied_attempts(limit=20):
    rows = (
        UserBehavior.query
        .filter(UserBehavior.event_type == "access")
        .filter(UserBehavior.is_allowed == False)
        .order_by(UserBehavior.created_at.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "permission_code": r.permission_code,
            "impact": r.impact,
            "channel": r.channel,
            "created_at": r.created_at.isoformat() if r.created_at else None
        }
        for r in rows
    ]


# ============================================================
#   4) تحليل حسب القناة (Channel Stats)
# ============================================================

def get_channel_stats():
    rows = (
        UserBehavior.query
        .filter(UserBehavior.event_type == "access")
        .with_entities(
            UserBehavior.channel,
            func.count(UserBehavior.id).label("count")
        )
        .group_by(UserBehavior.channel)
        .order_by(desc("count"))
        .all()
    )

    return [
        {
            "channel": r.channel,
            "count": int(r.count or 0)
        }
        for r in rows
    ]


# ============================================================
#   5) قائمة المستخدمين (للعرض فقط)
# ============================================================

def list_users():
    users = User.query.with_entities(
        User.id,
        User.name,
        User.email
    ).all()

    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email
        }
        for u in users
    ]