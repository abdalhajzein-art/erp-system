import os
from flask import Blueprint, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename

from utils.access_control import require_auth, permission_required

files_api = Blueprint(
    "files_api",
    __name__,
    url_prefix="/api/files"
)

UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "pdf", "txt", "csv"}


# ============================================================
#  التحقق من الامتداد
# ============================================================
def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# ============================================================
#  رفع ملف
# ============================================================
@files_api.post("/upload")
@require_auth
@permission_required("FILES_UPLOAD")
def upload_file():
    try:
        if "file" not in request.files:
            return jsonify({"ok": False, "error": "لم يتم إرسال أي ملف"}), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({"ok": False, "error": "اسم الملف فارغ"}), 400

        if not allowed_file(file.filename):
            return jsonify({"ok": False, "error": "امتداد الملف غير مسموح"}), 400

        # التأكد من وجود مجلد الرفع
        if not os.path.exists(UPLOAD_FOLDER):
            os.makedirs(UPLOAD_FOLDER)

        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)

        file.save(filepath)

        return jsonify({
            "ok": True,
            "message": "تم رفع الملف بنجاح",
            "filename": filename,
            "url": f"/api/files/{filename}"
        }), 201

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500



# ============================================================
#  جلب ملف
# ============================================================
@files_api.get("/<path:filename>")
@require_auth
@permission_required("FILES_VIEW")
def get_file(filename):
    try:
        filepath = os.path.join(UPLOAD_FOLDER, filename)

        if not os.path.exists(filepath):
            return jsonify({"ok": False, "error": "الملف غير موجود"}), 404

        return send_from_directory(UPLOAD_FOLDER, filename)

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500