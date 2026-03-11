from flask import Blueprint, render_template, request, redirect, url_for, flash
from models.users import User
from models.password_reset_token import PasswordResetToken
from flask_mail import Message
from flask import current_app

bp = Blueprint("password_reset", __name__, url_prefix="/")


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email")

        user = User.query.filter_by(email=email).first()

        # ما منقول إذا الإيميل موجود أو لا (لأسباب أمنية)
        if user:
            token = PasswordResetToken.generate_token(user.id)

            reset_link = f"http://localhost:5000/reset-password?token={token}"

            msg = Message(
                subject="استعادة كلمة المرور",
                recipients=[email],
                body=f"اضغط على الرابط التالي لإعادة تعيين كلمة المرور:\n\n{reset_link}\n\nالرابط صالح لمدة 15 دقيقة."
            )
            current_app.extensions['mail'].send(msg)

        flash("إذا كان البريد صحيحًا، سيتم إرسال رابط الاستعادة.")
        return redirect(url_for("password_reset.forgot_password"))

    return render_template("auth/forgot_password.html")