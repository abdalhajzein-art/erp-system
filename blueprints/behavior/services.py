from sqlalchemy import desc, func, case
from extensions import db
from models.user_behavior import UserBehavior
from models.users import User


# ============================
#   أعلى المستخدمين خطورة
# ============================
def get_risky_users(limit=10):
    rows = (
        UserBehavior.query
        .with_entities(
            UserBehavior.user_id,
            func.sum(
                (UserBehavior.is_allowed == False).cast(db.Integer) * 5 +
                (UserBehavior.is_sensitive == True).cast(db.Integer) * 2 +
                case(
                    (UserBehavior.impact == "IMPACT_HIGH", 1),
                    (UserBehavior.impact == "IMPACT_CRITICAL", 3),
                    else_=0
                )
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
            "risk_score": r.risk_score
        }
        for r in rows
    ]


# ============================
#   أكثر الصلاحيات الحساسة استخدامًا
# ============================
def get_sensitive_usage(limit=10):
    rows = (
        UserBehavior.query
        .filter_by(is_sensitive=True)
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
            "count": r.count
        }
        for r in rows
    ]


# ============================
#   محاولات الوصول المرفوضة
# ============================
def get_denied_attempts(limit=20):
    rows = (
        UserBehavior.query
        .filter_by(is_allowed=False)
        .order_by(UserBehavior.created_at.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "permission_code": r.permission_code,
            "created_at": r.created_at.isoformat() if r.created_at else None
        }
        for r in rows
    ]


# ============================
#   تحليل حسب القناة
# ============================
def get_channel_stats():
    rows = (
        UserBehavior.query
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
            "count": r.count
        }
        for r in rows
    ]


# ============================
#   قائمة المستخدمين (للعرض فقط)
# ============================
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