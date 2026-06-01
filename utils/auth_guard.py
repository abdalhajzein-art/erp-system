from flask import session, redirect, request
from rbac.models.sessions import Session
from datetime import datetime, timedelta
from extensions import db

EXEMPT_PATHS = [
    "/auth/login",
    "/auth/register",
    "/auth/forgot",
    "/auth/reset",
    "/static/",
]

# مدة الجلسة قبل التدوير (24 ساعة)
ROTATION_INTERVAL = timedelta(hours=24)

def register_auth_guard(app):
    @app.before_request
    def enforce_login():
        path = request.path

        # السماح للصفحات المستثناة
        for exempt in EXEMPT_PATHS:
            if path.startswith(exempt):
                return

        sid = session.get("session_id")
        if not sid:
            return redirect("/auth/login")

        s = Session.query.get(sid)
        if not s:
            session.clear()
            return redirect("/auth/login")

        # إذا الجلسة منتهية
        if s.logout_at is not None:
            session.clear()
            return redirect("/auth/login")

        # إذا الجلسة منتهية الصلاحية
        if s.expires_at < datetime.utcnow():
            s.logout_at = datetime.utcnow()
            db.session.commit()
            session.clear()
            return redirect("/auth/login")

        # حماية من سرقة الجلسة: User-Agent
        current_ua = request.headers.get("User-Agent")
        if s.user_agent != current_ua:
            session.clear()
            return redirect("/auth/login")

        # حماية من سرقة الجلسة: IP
        current_ip = request.remote_addr
        if s.ip_address != current_ip:
            session.clear()
            return redirect("/auth/login")

        # ============================================================
        # Session Rotation
        # ============================================================
        now = datetime.utcnow()
        if now - s.last_rotation_at > ROTATION_INTERVAL:
            # إنهاء الجلسة القديمة
            s.logout_at = now

            # إنشاء جلسة جديدة
            new_s = Session(
                user_id=s.user_id,
                tenant_id=s.tenant_id,
                ip_address=current_ip,
                user_agent=current_ua,
                last_rotation_at=now,
                expires_at=now + timedelta(days=7)
            )

            db.session.add(new_s)
            db.session.commit()

            # تحديث session_id في الكوكي
            session["session_id"] = new_s.id

        return