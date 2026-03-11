from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.stock.services import (
    create_stock_movement,
    create_stock_transfer,
    orm_movements,
    orm_transfers,
    adjust_stock,
    correct_stock,
    report_stock,
)

bp = Blueprint("stock_api", __name__, url_prefix="/api/stock")


# ============================================================
#   1) قائمة الحركات (IN / OUT)
# ============================================================
@bp.get("/movements")
@require_auth
@permission_required("STOCK_VIEW")
def api_movements():
    return {"ok": True, "movements": orm_movements()}


# ============================================================
#   2) قائمة التحويلات بين المستودعات
# ============================================================
@bp.get("/transfers")
@require_auth
@permission_required("STOCK_VIEW")
def api_transfers():
    return {"ok": True, "transfers": orm_transfers()}


# ============================================================
#   3) إنشاء تحويل مخزون
# ============================================================
@bp.post("/transfer")
@require_auth
@permission_required("STOCK_EDIT")
def api_create_transfer():
    data = request.get_json() or {}

    try:
        create_stock_transfer(data)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   4) إنشاء حركة مخزون (IN / OUT)
# ============================================================
@bp.post("/movement")
@require_auth
@permission_required("STOCK_EDIT")
def api_create_movement():
    data = request.get_json() or {}

    try:
        create_stock_movement(data)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   5) الجرد (Adjust)
# ============================================================
@bp.post("/adjust")
@require_auth
@permission_required("STOCK_EDIT")
def api_adjust_stock():
    data = request.get_json() or {}

    try:
        adjust_stock(data)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   6) التصحيح (Correct)
# ============================================================
@bp.post("/correct")
@require_auth
@permission_required("STOCK_EDIT")
def api_correct_stock():
    data = request.get_json() or {}

    try:
        correct_stock(data)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   7) تقرير المخزون
# ============================================================
@bp.get("/report")
@require_auth
@permission_required("STOCK_VIEW")
def api_stock_report():
    filters = {
        "item_id": request.args.get("item_id"),
        "warehouse_id": request.args.get("warehouse_id"),
    }

    report = report_stock(filters)
    return {"ok": True, "report": report}