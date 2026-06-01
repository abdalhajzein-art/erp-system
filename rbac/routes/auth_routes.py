from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, current_app
from extensions import db
from rbac.models.users import User
from rbac.models.sessions import Session
from flask_login import login_user, logout_user, current_user
from datetime import datetime, timedelta
from sqlalchemy import func
import uuid

bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth",
    template_folder="../templates/auth"
)


# ============================================================
# تسجيل الدخول
# ============================================================
@bp.route("/login", methods=["GET", "POST"])
def login():

    # تنظيف أي impersonation سابق
    session.pop("impersonate_original_user_id", None)

    if current_user.is_authenticated:
        return redirect("/welcome")

    if request.method == "POST":
        identifier = request.form.get("identifier")
        password = request.form.get("password")

        # تنظيف الإدخال
        clean_identifier = identifier.strip().lower()

        # ------------------------------------------------------------
        # 1) البحث عن المستخدم بالإيميل أو اسم المستخدم
        # ------------------------------------------------------------
        user = User.query.filter(
            (func.lower(func.trim(User.email)) == clean_identifier) |
            (func.lower(func.trim(User.username)) == clean_identifier)
        ).first()

        # ------------------------------------------------------------
        # 2) إذا ما لقيناه → فشل
        # ------------------------------------------------------------
        if not user:
            return render_template("auth/login.html", error="بيانات الدخول غير صحيحة")

        # ------------------------------------------------------------
        # حالة الحساب
        # ------------------------------------------------------------
        if not user.is_active:
            return render_template("auth/login.html", error="الحساب غير مفعل")

        if user.is_suspended:
            return render_template("auth/login.html", error="تم تعليق الحساب")

        if user.suspended_until and user.suspended_until > datetime.utcnow():
            remaining = int((user.suspended_until - datetime.utcnow()).total_seconds() / 60)
            return render_template("auth/login.html", error=f"تم إيقاف الحساب مؤقتًا. حاول بعد {remaining} دقيقة")

        # ------------------------------------------------------------
        # التحقق من كلمة المرور
        # ------------------------------------------------------------
        if not user.check_password(password):
            user.failed_attempts += 1
            user.last_failed_at = datetime.utcnow()

            if user.failed_attempts >= 5:
                user.suspended_until = datetime.utcnow() + timedelta(minutes=10)

            db.session.commit()
            return render_template("auth/login.html", error="بيانات الدخول غير صحيحة")

        # ------------------------------------------------------------
        # نجاح تسجيل الدخول
        # ------------------------------------------------------------
        user.failed_attempts = 0
        user.suspended_until = None
        user.last_login_at = datetime.utcnow()
        db.session.commit()

        login_user(user)

        session["tenant_id"] = user.tenant_id
        session["current_tenant_id"] = user.tenant_id
        session.modified = True

        # ------------------------------------------------------------
        # إنشاء جلسة جديدة
        # ------------------------------------------------------------
        device_token = str(uuid.uuid4())

        new_session = Session(
            user_id=user.id,
            tenant_id=getattr(user, "tenant_id", None),
            ip_address=request.remote_addr,
            user_agent=request.headers.get("User-Agent"),
            device_token=device_token,
            session_type="web",
            login_at=datetime.utcnow(),
            last_activity_at=datetime.utcnow(),
            last_rotation_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=7)
        )

        new_session.update_fingerprint()

        db.session.add(new_session)
        db.session.commit()

        session["session_id"] = new_session.id
        session["device_token"] = device_token
        session["user_id"] = user.id

        # ------------------------------------------------------------
        # إضافة Cookie X-SESSION-ID للجلسة الحالية
        # ------------------------------------------------------------
        resp = redirect("/welcome")
        resp.set_cookie(
            "X-SESSION-ID",
            str(new_session.id),
            httponly=True,
            samesite="Lax",
            secure=False
        )
        return resp

    return render_template("auth/login.html")


# ============================================================
# تسجيل الخروج
# ============================================================
@bp.route("/logout")
def logout():

    # امسح أي impersonation قبل تسجيل الخروج
    session.pop("impersonate_original_user_id", None)

    sid = session.get("session_id")

    if sid:
        s = Session.query.get(sid)
        if s and not s.logout_at:
            s.mark_logout(by="user")
            db.session.commit()

    session.clear()
    logout_user()

    return redirect(url_for("auth.login"))