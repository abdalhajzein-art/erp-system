from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_mail import Message
from datetime import datetime

from rbac.models.users import User
from rbac.models.password_reset_token import PasswordResetToken
from extensions import db

bp = Blueprint(
    "password_reset",
    __name__,
    url_prefix="/auth",
    template_folder="../templates/auth"
)

# ============================================================
#   صفحة "نسيت كلمة المرور"
# ============================================================

@bp.route("/forgot", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        identifier = request.form.get("identifier")

        user = User.query.filter(
            (User.email == identifier) | (User.name == identifier)
        ).first()

        # لأسباب أمنية: لا نكشف إذا الإيميل موجود أو لا
        if user:
            # لا نرسل توكن إذا الحساب موقوف أو غير مفعل
            if not user.is_active or getattr(user, "is_suspended", False):
                flash("إذا كانت البيانات صحيحة، تم إرسال رابط الاستعادة.")
                return redirect(url_for("password_reset.forgot_password"))

            token = PasswordResetToken.generate_token(user.id)
            reset_link = f"{request.host_url}auth/reset?token={token}"

            # 🔧 إرسال البريد قد يفشل (خطة مجانية بلا SMTP مُهيّأ) —
            # الانهيار (500) على أي بريد موجود كان يكسر الميزة كاملة في الإنتاج.
            try:
                msg = Message(
                    subject="استعادة كلمة المرور",
                    sender=current_app.config.get("MAIL_USERNAME"),
                    recipients=[user.email],
                    body=(
                        "اضغط على الرابط التالي لإعادة تعيين كلمة المرور:\n\n"
                        f"{reset_link}\n\n"
                        "الرابط صالح لمدة 15 دقيقة."
                    )
                )
                current_app.extensions["mail"].send(msg)
            except Exception as mail_error:
                current_app.logger.warning(
                    "تعذر إرسال بريد استعادة كلمة المرور: %s", mail_error
                )

        flash("إذا كانت البيانات صحيحة، تم إرسال رابط الاستعادة.")
        return redirect(url_for("password_reset.forgot_password"))

    return render_template("auth/forgot.html")


# ============================================================
#   صفحة إعادة تعيين كلمة المرور
# ============================================================

@bp.route("/reset", methods=["GET", "POST"])
def reset_password():
    token_value = (
        request.args.get("token")
        if request.method == "GET"
        else request.form.get("token")
    )

    token = PasswordResetToken.query.filter_by(token=token_value).first()

    # ------------------------------------------------------------
    # التحقق من صلاحية التوكن
    # ------------------------------------------------------------
    if not token or not token.is_valid():
        return render_template("auth/reset_invalid.html", error="الرابط غير صالح أو منتهي")

    if request.method == "POST":
        new_password = request.form.get("password")

        user = User.query.get(token.user_id)

        # حماية إضافية: لا نسمح بتغيير كلمة مرور مستخدم موقوف
        if getattr(user, "is_suspended", False):
            return render_template("auth/reset_invalid.html", error="لا يمكن تغيير كلمة المرور لهذا الحساب")

        # تغيير كلمة المرور
        user.set_password(new_password)

        # تعليم التوكن كمستخدم
        token.mark_used()

        db.session.commit()

        flash("تم تغيير كلمة المرور بنجاح")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset.html", token=token_value)