import os
from flask import Blueprint, request, jsonify, send_file, g
from werkzeug.utils import secure_filename
from extensions import db
from modules.files.models.files_model import File

from rbac.middleware.access_control import permission_required

files_api = Blueprint(
    "files_api",
    __name__,
    url_prefix="/api/files"
)

UPLOAD_ROOT = "uploads"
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
#  رفع ملف لأي كيان
# ============================================================
@files_api.post("/<entity_type>/<int:entity_id>/upload")
@permission_required("files.upload")
def upload_file(entity_type, entity_id):
    try:
        if "file" not in request.files:
            return jsonify({"ok": False, "error": "لم يتم إرسال أي ملف"}), 400

        file = request.files["file"]

        if not file.filename:
            return jsonify({"ok": False, "error": "اسم الملف فارغ"}), 400

        if not allowed_file(file.filename):
            return jsonify({"ok": False, "error": "امتداد الملف غير مسموح"}), 400

        folder = os.path.join(UPLOAD_ROOT, entity_type, str(entity_id))
        os.makedirs(folder, exist_ok=True)

        filename = secure_filename(file.filename)
        filepath = os.path.join(folder, filename)
        file.save(filepath)

        # 🔥 tenant_id الصحيح
        tenant_id = getattr(g, "current_tenant_id", None)

        new_file = File(
            entity_type=entity_type,
            entity_id=entity_id,
            name=filename,
            path=filename,
            mimetype=file.mimetype,
            size=os.path.getsize(filepath),
            tenant_id=tenant_id
        )

        db.session.add(new_file)
        db.session.flush()              # 🔥 يعطي ID بدون commit

        file_data = new_file.to_dict()  # 🔥 نأخذ البيانات قبل expire_all()

        db.session.commit()             # 🔥 الآن commit آمن

        return jsonify({
            "ok": True,
            "file": file_data
        }), 201

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)}), 500


# ============================================================
#  جلب ملفات كيان معيّن
# ============================================================
@files_api.get("/<entity_type>/<int:entity_id>")
@permission_required("files.view")
def list_entity_files(entity_type, entity_id):
    try:
        files = File.query.filter_by(
            entity_type=entity_type,
            entity_id=entity_id
        ).order_by(File.created_at.desc()).all()

        return jsonify({
            "ok": True,
            "files": [f.to_dict() for f in files]
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ============================================================
#  تحميل ملف
# ============================================================
@files_api.get("/download/<int:file_id>")
@permission_required("files.view")
def download_file(file_id):
    try:
        file = File.query.get(file_id)
        if not file:
            return jsonify({"ok": False, "error": "الملف غير موجود"}), 404

        full_path = file.full_path

        if not os.path.exists(full_path):
            return jsonify({"ok": False, "error": "الملف غير موجود على القرص"}), 404

        return send_file(full_path, mimetype=file.mimetype, as_attachment=True)

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ============================================================
#  حذف ملف
# ============================================================
@files_api.delete("/<int:file_id>")
@permission_required("files.delete")
def delete_file(file_id):
    try:
        file = File.query.get(file_id)
        if not file:
            return jsonify({"ok": False, "error": "الملف غير موجود"}), 404

        full_path = file.full_path

        if os.path.exists(full_path):
            os.remove(full_path)

        db.session.delete(file)
        db.session.commit()

        return jsonify({"ok": True})

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ============================================================
#  إعادة تسمية ملف
# ============================================================
@files_api.put("/<int:file_id>/rename")
@permission_required("files.rename")
def rename_file(file_id):
    try:
        data = request.json
        new_name = data.get("new_name")

        if not new_name:
            return jsonify({"ok": False, "error": "اسم جديد غير صالح"}), 400

        file = File.query.get(file_id)
        if not file:
            return jsonify({"ok": False, "error": "الملف غير موجود"}), 404

        new_name = secure_filename(new_name)
        old_path = file.full_path

        new_path = os.path.join(
            UPLOAD_ROOT,
            file.entity_type,
            str(file.entity_id),
            new_name
        )

        os.rename(old_path, new_path)

        file.name = new_name
        file.path = new_name
        db.session.commit()

        return jsonify({"ok": True, "file": file.to_dict()})

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500