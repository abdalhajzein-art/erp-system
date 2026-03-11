from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from extensions import db
from models.stock_transfer import StockTransfer
from models.inventory import InventoryItem
from datetime import datetime

stock_transfer_api = Blueprint(
    "stock_transfer_api",
    __name__,
    url_prefix="/api/stock-transfer"
)


# ============================================================
#  إنشاء تحويل مخزون بين مستودعين
# ============================================================
@stock_transfer_api.post("")
@require_auth
@permission_required("STOCK_EDIT")
def stock_transfer():
    try:
        data = request.get_json() or {}

        item_id = data.get("item_id")
        from_warehouse = data.get("from_warehouse")
        to_warehouse = data.get("to_warehouse")
        qty = data.get("qty")

        # -------------------------
        #  التحقق من البيانات
        # -------------------------
        if not item_id or not from_warehouse or not to_warehouse or not qty:
            return jsonify({
                "ok": False,
                "error": "item_id و from_warehouse و to_warehouse و qty مطلوبة"
            }), 400

        if from_warehouse == to_warehouse:
            return jsonify({
                "ok": False,
                "error": "لا يمكن التحويل لنفس المستودع"
            }), 400

        # -------------------------
        #  إنشاء سجل التحويل
        # -------------------------
        transfer = StockTransfer(
            item_id=item_id,
            from_warehouse_id=from_warehouse,
            to_warehouse_id=to_warehouse,
            quantity=qty,
            transfer_date=datetime.utcnow()
        )
        db.session.add(transfer)
        db.session.flush()  # للحصول على transfer.id

        # ---------------------------
        # 1) خصم من المستودع المصدر
        # ---------------------------
        inv_from = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=from_warehouse
        ).first()

        if not inv_from:
            db.session.rollback()
            return jsonify({
                "ok": False,
                "error": "لا يوجد مخزون في المستودع المصدر"
            }), 400

        try:
            inv_from.apply_out(qty, "TRANSFER_OUT", transfer.id)
        except Exception as e:
            db.session.rollback()
            return jsonify({"ok": False, "error": str(e)}), 400

        # ---------------------------
        # 2) إضافة للمستودع الوجهة
        # ---------------------------
        inv_to = InventoryItem.query.filter_by(
            item_id=item_id,
            warehouse_id=to_warehouse
        ).first()

        if not inv_to:
            inv_to = InventoryItem(
                item_id=item_id,
                warehouse_id=to_warehouse,
                on_hand=0,
                reserved=0,
                incoming=0
            )
            db.session.add(inv_to)
            db.session.flush()

        inv_to.apply_in(qty, "TRANSFER_IN", transfer.id)

        db.session.commit()

        return jsonify({
            "ok": True,
            "message": "تم تنفيذ تحويل المخزون بنجاح",
            "transfer_id": transfer.id
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500