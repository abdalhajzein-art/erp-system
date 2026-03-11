from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models.users import User
from models.password_reset_token import PasswordResetToken
from flask_mail import Message
from flask import current_app
from datetime import datetime
import uuid

bp = Blueprint("auth", __name__, url_prefix="/auth")


# ============================================================
# تسجيل الدخول
# ============================================================
@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect("/welcome")

    if request.method == "POST":
        identifier = request.form.get("identifier")
        password = request.form.get("password")

        user = User.query.filter(
            (User.email == identifier) | (User.name == identifier)
        ).first()

        if not user or not user.is_active:
            return render_template("auth/login.html", error="المستخدم غير موجود أو غير مفعل")

        if not check_password_hash(user.password, password):
            return render_template("auth/login.html", error="بيانات الدخول غير صحيحة")

        login_user(user)

        session["user_id"] = user.id
        session["user_name"] = user.name
        session["device_token"] = str(uuid.uuid4())

        return redirect("/welcome")

    return render_template("auth/login.html")


# ============================================================
# إنشاء حساب جديد
# ============================================================
@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        if not name or not email or not password:
            return render_template("auth/register.html", error="الرجاء تعبئة جميع الحقول")

        existing = User.query.filter_by(email=email).first()
        if existing:
            return render_template("auth/register.html", error="البريد مستخدم مسبقاً")

        new_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            is_active=True
        )

        db.session.add(new_user)
        db.session.commit()

        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


# ============================================================
# هل نسيت كلمة السر؟  (إرسال رابط الاستعادة)
# ============================================================
@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        identifier = request.form.get("identifier")

        user = User.query.filter(
            (User.email == identifier) | (User.name == identifier)
        ).first()

        # لأسباب أمنية: نفس الرسالة سواء موجود أو غير موجود
        if user:
            token = PasswordResetToken.generate_token(user.id)
            reset_link = f"http://localhost:5000/auth/reset?token={token}"

            msg = Message(
                subject="استعادة كلمة المرور",
                recipients=[user.email],
                body=f"اضغط على الرابط التالي لإعادة تعيين كلمة المرور:\n\n{reset_link}\n\nالرابط صالح لمدة 15 دقيقة."
            )
            current_app.extensions['mail'].send(msg)

        return render_template("auth/forgot.html", success="إذا كانت البيانات صحيحة، تم إرسال رابط الاستعادة")

    return render_template("auth/forgot.html")


# ============================================================
# صفحة إعادة تعيين كلمة المرور
# ============================================================
@bp.route("/reset", methods=["GET", "POST"])
def reset():
    token_value = request.args.get("token") if request.method == "GET" else request.form.get("token")

    token = PasswordResetToken.query.filter_by(token=token_value, used=False).first()

    if not token:
        return render_template("auth/reset_invalid.html", error="الرابط غير صالح")

    if token.expires_at < datetime.utcnow():
        return render_template("auth/reset_invalid.html", error="انتهت صلاحية الرابط")

    if request.method == "POST":
        new_password = request.form.get("password")

        user = User.query.get(token.user_id)
        user.password = generate_password_hash(new_password)

        token.used = True
        db.session.commit()

        flash("تم تغيير كلمة المرور بنجاح")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset.html", token=token_value)


# ============================================================
# تسجيل الخروج
# ============================================================
@bp.route("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("auth.login"))