from extensions import db
from rbac.models.users import User
from rbac.models.roles import Role
from rbac.models.userroles import UserRole
from rbac.models.sessions import Session
from rbac.models.rolepermissions import RolePermission
from rbac.models.user_permission_overrides import UserPermissionOverride


# ============================================================
# LIST USERS
# ============================================================
def list_users():
    users = User.query.order_by(User.id.desc()).all()

    return [
        {
            "id": u.id,
            "name": u.username or u.email,
            "email": u.email,
            "is_active": u.is_active,
            "is_owner": u.is_owner,
            "is_suspended": u.is_suspended,
            "last_login_at": u.last_login_at.strftime("%Y-%m-%d %H:%M") if u.last_login_at else None,
            "roles": [r.name for r in u.roles],
        }
        for u in users
    ]


# ============================================================
# GET USER
# ============================================================
def get_user(user_id):
    u = User.query.get_or_404(user_id)

    return {
        "id": u.id,
        "name": u.username or u.email,
        "email": u.email,
        "is_active": u.is_active,
        "is_owner": u.is_owner,
        "is_suspended": u.is_suspended,
        "last_login_at": u.last_login_at.strftime("%Y-%m-%d %H:%M") if u.last_login_at else None,
        "roles": [r.name for r in u.roles],
    }


# ============================================================
# GET USER ROLES
# ============================================================
def get_user_roles(user_id):
    rps = UserRole.query.filter_by(user_id=user_id).all()
    return [rp.role_id for rp in rps]


# ============================================================
# 🔥 NEW — تحميل صلاحيات المستخدم
# ============================================================
def load_user_permissions(user_id):
    """
    يجمع صلاحيات المستخدم من:
    - الدور
    - overrides
    - قواعد الحساسية
    - قواعد behavior engine
    - session security
    """

    # ------------------------------------------------------------
    # 1) صلاحيات الدور
    # ------------------------------------------------------------
    role_ids = [ur.role_id for ur in UserRole.query.filter_by(user_id=user_id).all()]

    role_perms = {
        rp.permission.code
        for rp in RolePermission.query.filter(RolePermission.role_id.in_(role_ids)).all()
    }

    # ------------------------------------------------------------
    # 2) Overrides
    # ------------------------------------------------------------
    overrides = UserPermissionOverride.get_override_codes(user_id)

    # allow=True → إضافة  
    # allow=False → حذف  
    for code, allow in overrides.items():
        if allow:
            role_perms.add(code)
        else:
            role_perms.discard(code)

    # ------------------------------------------------------------
    # 3) قواعد الحساسية (مستقبلًا)
    # ------------------------------------------------------------
    # مثال: منع صلاحيات معينة إذا كان المستخدم موقوفًا
    user = User.query.get(user_id)
    if user.is_suspended:
        role_perms = {c for c in role_perms if not c.startswith("SALES_")}

    # ------------------------------------------------------------
    # 4) Behavior Engine (placeholder)
    # ------------------------------------------------------------
    # هنا يمكن إضافة قواعد ديناميكية مستقبلًا

    # ------------------------------------------------------------
    # 5) Session Security (placeholder)
    # ------------------------------------------------------------
    # مثال: إذا الجلسة تحتاج rotation → منع صلاحيات حساسة
    # سيتم ربطها لاحقًا مع session middleware

    return sorted(list(role_perms))


# ============================================================
# GET SESSION INFO
# ============================================================
def get_session_info(user_id):
    user = User.query.get_or_404(user_id)

    base_user_info = {
        "id": user.id,
        "name": user.username,
        "email": user.email,
        "is_owner": user.is_owner,
        "is_active": user.is_active,
        "is_suspended": user.is_suspended,
        "last_login_at": user.last_login_at.strftime("%Y-%m-%d %H:%M") if user.last_login_at else None,
        "roles": [r.name for r in user.roles],
        "permissions": load_user_permissions(user_id),   # 🔥 NEW
    }

    # آخر جلسة
    last_session = (
        Session.query
        .filter_by(user_id=user_id)
        .order_by(Session.login_at.desc())
        .first()
    )

    if not last_session:
        session_info = {k: None for k in [
            "id", "ip_address", "user_agent", "login_at", "logout_at",
            "last_activity_at", "last_rotation_at", "expires_at",
            "is_active", "force_terminated", "force_terminated_reason",
            "terminated_by", "session_type", "hijack_detected",
            "rotation_required"
        ]}
    else:
        session_info = {
            "id": last_session.id,
            "ip_address": last_session.ip_address,
            "user_agent": last_session.user_agent,
            "login_at": last_session.login_at.strftime("%Y-%m-%d %H:%M") if last_session.login_at else None,
            "logout_at": last_session.logout_at.strftime("%Y-%m-%d %H:%M") if last_session.logout_at else None,
            "last_activity_at": last_session.last_activity_at.strftime("%Y-%m-%d %H:%M") if last_session.last_activity_at else None,
            "last_rotation_at": last_session.last_rotation_at.strftime("%Y-%m-%d %H:%M") if last_session.last_rotation_at else None,
            "expires_at": last_session.expires_at.strftime("%Y-%m-%d %H:%M") if last_session.expires_at else None,
            "is_active": last_session.is_active,
            "force_terminated": last_session.force_terminated,
            "force_terminated_reason": last_session.force_terminated_reason,
            "terminated_by": last_session.terminated_by,
            "session_type": last_session.session_type,
            "hijack_detected": last_session.hijack_detected,
            "rotation_required": last_session.rotation_required,
        }

    # كل الجلسات النشطة
    active_sessions = (
        Session.query
        .filter(
            Session.user_id == user_id,
            Session.is_active == True
        )
        .order_by(Session.login_at.desc())
        .all()
    )

    active_sessions_list = [
        {
            "id": s.id,
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "login_at": s.login_at.strftime("%Y-%m-%d %H:%M") if s.login_at else None,
            "last_activity_at": s.last_activity_at.strftime("%Y-%m-%d %H:%M") if s.last_activity_at else None,
            "session_type": s.session_type,
            "hijack_detected": s.hijack_detected,
            "rotation_required": s.rotation_required,
        }
        for s in active_sessions
    ]

    return {
        "user": base_user_info,
        "session": session_info,
        "active_sessions": active_sessions_list,
    }


# ============================================================
# TERMINATE SESSIONS
# ============================================================
def terminate_sessions(user_id):
    sessions = Session.query.filter(
        Session.user_id == user_id,
        Session.is_active == True,
        Session.logout_at.is_(None)
    ).all()

    for s in sessions:
        s.mark_force_terminated(reason="Terminated by admin", by="admin")

    db.session.commit()

    # إرسال SSE KILL
    try:
        from app import sse_connections
        uid = str(user_id)
        if uid in sse_connections:
            sse_connections[uid].append("KILL")
    except Exception:
        pass

    return True
    
# ============================================================
# TERMINATE SINGLE SESSION
# ============================================================
def terminate_session(session_id):
    s = Session.query.get(session_id)
    if not s:
        return False

    if s.is_active and s.logout_at is None:
        s.mark_force_terminated(reason="Terminated by admin", by="admin")
        db.session.commit()

        # إرسال SSE KILL للجلسة المحددة
        try:
            from app import sse_connections
            uid = str(s.user_id)
            if uid in sse_connections:
                sse_connections[uid].append("KILL")
        except Exception:
            pass

    return True    