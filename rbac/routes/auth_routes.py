from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, current_app
from rbac.utils.client_ip import client_ip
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
        return redirect("/welcome/")

    if request.method == "POST":
        # قبول identifier أو email (توافق أوسع مع مديري كلمات السر
        # وأي عملاء يرسلون email) + تحقق من القيم الناقصة قبل .strip()
        identifier = request.form.get("identifier") or request.form.get("email") or ""
        password = request.form.get("password") or ""

        if not identifier or not password:
            return render_template("auth/login.html", error="يرجى إدخال البريد/اسم المستخدم وكلمة السر")

        # تنظيف الإدخال
        clean_identifier = identifier.strip().lower()

        # 1) البحث عن المستخدم
        user = User.query.filter(
            (func.lower(func.trim(User.email)) == clean_identifier) |
            (func.lower(func.trim(User.username)) == clean_identifier)
        ).first()

        if not user:
            return render_template("auth/login.html", error="بيانات الدخول غير صحيحة")

        if not user.is_active:
            return render_template("auth/login.html", error="الحساب غير مفعل")

        if user.is_suspended:
            return render_template("auth/login.html", error="تم تعليق الحساب")

        if user.suspended_until and user.suspended_until > datetime.utcnow():
            remaining = int((user.suspended_until - datetime.utcnow()).total_seconds() / 60)
            return render_template("auth/login.html", error=f"تم إيقاف الحساب مؤقتًا. حاول بعد {remaining} دقيقة")

        if not user.check_password(password):
            user.failed_attempts += 1
            user.last_failed_at = datetime.utcnow()
            if user.failed_attempts >= 5:
                user.suspended_until = datetime.utcnow() + timedelta(minutes=10)
            db.session.commit()
            return render_template("auth/login.html", error="بيانات الدخول غير صحيحة")

        # نجاح كلمة المرور
        user.failed_attempts = 0
        user.suspended_until = None
        user.last_login_at = datetime.utcnow()
        db.session.commit()

        if user.totp_enabled:
            session["pending_totp_user_id"] = user.id
            session.modified = True
            return redirect(url_for("auth.totp"))

        return _complete_login(user)

    return render_template("auth/login.html")


def _complete_login(user):
        login_user(user)

        session["tenant_id"] = user.tenant_id
        session["current_tenant_id"] = user.tenant_id
        session.modified = True

        # إنشاء جلسة جديدة
        device_token = str(uuid.uuid4())
        new_session = Session(
            user_id=user.id,
            tenant_id=getattr(user, "tenant_id", None),
            ip_address=client_ip(),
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
        # منطق التوجيه الذكي (السيستم أونر إلى الشركات، البقية إلى الترحيب)
        # ------------------------------------------------------------
        is_owner = bool(user.is_owner)
        # المرحلة 6: المسار المقصود مباشرةً بالشرطة المقطعية — إعادة التوجيه إلى /welcome بلا
        # شرطة تُضيف قفزة 308 بعد قفزة الدخول، وقد أظهر التحقق الحي أن المتصفح يرسل في
        # القفزة الثانية ملف تعريف الجلسة القديم (الضيف) فيُطرد المستخدم بعد الدخول مباشرة.
        target_url = "/system-owner/companies" if is_owner else "/welcome/"
        
        # المرحلة 6: لم يعد يُضبط ملف تعريف منفصل X-SESSION-ID — الخوادم خلف وكلاء
        # PythonAnywhere تحتفظ بآخر ترويسة Cookie فقط، والمتصفح (HTTP/2) يرسل ملفات
        # التعريف في ترويسات متعددة فيضيع ملف الجلسة ويُطرد المستخدم بعد الدخول مباشرة.
        # معرّف الجلسة متاح أصلًا في session["session_id"] ولا يقرأ X-SESSION-ID أي كود خادمي.
        return redirect(target_url)


@bp.route("/totp", methods=["GET", "POST"])
def totp():
    user_id = session.get("pending_totp_user_id")
    user = db.session.get(User, int(user_id)) if user_id else None
    if not user or not user.totp_enabled:
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        from rbac.security.totp import verify_totp
        code = (request.form.get("code") or "").strip()
        if verify_totp(user.totp_secret, code):
            session.pop("pending_totp_user_id", None)
            return _complete_login(user)
        return render_template("auth/totp.html", error="رمز المصادقة غير صحيح")
    return render_template("auth/totp.html")

# ============================================================
# تسجيل الخروج
# ============================================================
@bp.route("/logout")
def logout():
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
