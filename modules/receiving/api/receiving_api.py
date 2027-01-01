from flask import Blueprint, request, jsonify
from flask_login import login_required
from extensions import db

from rbac.middleware.access_control import permission_required

from modules.receiving.services.receiving_service import ReceivingService
from modules.receiving.models.receiving_header import ReceivingHeader

receiving_api = Blueprint("receiving_api", __name__, url_prefix="/api")


# ============================================================
#   إنشاء مستند استلام جديد (GRN)
#   🔒 محمي: كان مكشوفاً بلا توثيق — كتابة مخزون عبر أي عميل
# ============================================================
@receiving_api.route("/receiving/create", methods=["POST"])
@login_required
@permission_required("purchase_orders.receive")
def create_receiving():
    data = request.get_json() or {}
    po_id = data.get("po_id")

    if not po_id:
        return jsonify({"ok": False, "error": "po_id مطلوب"}), 400

    try:
        header = ReceivingService.create_receiving(po_id=po_id)
        return jsonify({
            "ok": True,
            "message": "تم إنشاء مستند الاستلام",
            "receiving_id": header.id,
            "status": header.status
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   تأكيد الاستلام — إنشاء سطور الاستلام وتحديث المخزون
#   🔒 محمي بنفس الطريقة (كتابة مخزون)
# ============================================================
@receiving_api.route("/receiving/confirm/<int:receiving_id>", methods=["POST"])
@login_required
@permission_required("purchase_orders.receive")
def confirm_receiving(receiving_id):

    data = request.get_json() or {}
    lines = data.get("lines", [])

    if not isinstance(lines, list):
        return jsonify({"ok": False, "error": "صيغة السطور غير صحيحة"}), 400

    header = ReceivingHeader.query.get(receiving_id)
    if not header:
        return jsonify({"ok": False, "error": "مستند الاستلام غير موجود"}), 404

    if not header.is_draft:
        return jsonify({"ok": False, "error": "لا يمكن تأكيد مستند غير مسودّة"}), 400

    try:
        header = ReceivingService.confirm_receiving(receiving_id, lines)
        return jsonify({
            "ok": True,
            "message": "تم تأكيد الاستلام",
            "receiving_id": header.id,
            "status": header.status,
            "received_at": header.received_at
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
#   جلب مستند استلام — 🔒 كان بلا توثيق: أي عميل يقرأ مستند استلام بمعرّفه
# ============================================================
@receiving_api.route("/receiving/<int:receiving_id>", methods=["GET"])
@login_required
@permission_required("purchase_orders.view")
def get_receiving(receiving_id):
    header = ReceivingService.get_receiving(receiving_id)
    if not header:
        return jsonify({"ok": False, "error": "غير موجود"}), 404

    return jsonify({
        "ok": True,
        "receiving": {
            "id": header.id,
            "po_id": header.po_id,
            "status": header.status,
            "received_at": header.received_at,
            "notes": header.notes,
            "lines": [
                {
                    "id": ln.id,
                    "po_item_id": ln.po_item_id,
                    "item_id": ln.item_id,
                    "received_qty": ln.received_qty,
                    "unit_price": ln.unit_price,
                    "unit": ln.unit,
                    "note": ln.note,
                }
                for ln in header.lines
            ]
        }
    })