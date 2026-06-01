import os
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from extensions import db


# ============================
# UPDATE PROFILE DATA
# ============================
def update_profile(user, data, file=None):
    user.name = data.get("name")
    user.email = data.get("email")
    user.phone = data.get("phone")

    # رفع صورة شخصية
    if file and file.filename:
        filename = secure_filename(file.filename)
        upload_path = os.path.join("static/uploads", filename)
        file.save(upload_path)
        user.avatar = filename

    db.session.commit()
    return True


# ============================
# CHANGE PASSWORD
# ============================
def change_password(user, old_password, new_password, confirm_password):

    # التحقق من كلمة المرور الحالية
    if not check_password_hash(user.password, old_password):
        return "wrong_old_password"

    # التحقق من التطابق
    if new_password != confirm_password:
        return "password_mismatch"

    # تحديث كلمة المرور
    user.password = generate_password_hash(new_password)
    db.session.commit()

    return "success"