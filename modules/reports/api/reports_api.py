from flask import Blueprint, request, jsonify, session
from rbac.middleware.access_control import permission_required

from modules.inventory.models.inventory_model import InventoryItem
from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem
from modules.purchase_orders.models.purchase_order_model import (
    PurchaseOrder,
    PurchaseOrderItem,
)
from modules.inventory.models.stock_movement_model import StockMovement
from extensions import db
from sqlalchemy import func

reports_api = Blueprint(
    "reports_api",
    __name__,
    url_prefix="/api/reports"
)


# ============================================================
#  تقرير المخزون الحالي
# ============================================================
@reports_api.get("/inventory")
@permission_required("inventory.view")
def report_inventory():
    try:
        items = InventoryItem.query.order_by(InventoryItem.id.desc()).all()

        return jsonify({
            "ok": True,
            "count": len(items),
            "items": [i.to_dict() for i in items]
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ============================================================
#  تقرير مبيعات خلال فترة
# ============================================================
@reports_api.get("/sales")
@permission_required("sales_orders.view")
def report_sales():
    try:
        start = request.args.get("start")
        end = request.args.get("end")

        query = db.session.query(
            SalesOrderItem.item_id,
            func.sum(SalesOrderItem.quantity).label("total_qty"),
            func.sum(SalesOrderItem.total_price).label("total_amount")
        ).join(SalesOrder)

        if start:
            query = query.filter(SalesOrder.order_date >= start)
        if end:
            query = query.filter(SalesOrder.order_date <= end)

        query = query.group_by(SalesOrderItem.item_id).all()

        result = [
            {
                "item_id": row.item_id,
                "total_qty": row.total_qty,
                "total_amount": row.total_amount
            }
            for row in query
        ]

        return jsonify({
            "ok": True,
            "count": len(result),
            "items": result
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ============================================================
#  تقرير مشتريات خلال فترة
# ============================================================
@reports_api.get("/purchases")
@permission_required("purchase_orders.view")
def report_purchases():
    try:
        start = request.args.get("start")
        end = request.args.get("end")

        query = db.session.query(
            PurchaseOrderItem.item_id,
            func.sum(PurchaseOrderItem.quantity).label("total_qty"),
            func.sum(PurchaseOrderItem.total_price).label("total_amount")
        ).join(PurchaseOrder)

        if start:
            query = query.filter(PurchaseOrder.order_date >= start)
        if end:
            query = query.filter(PurchaseOrder.order_date <= end)

        query = query.group_by(PurchaseOrderItem.item_id).all()

        result = [
            {
                "item_id": row.item_id,
                "total_qty": row.total_qty,
                "total_amount": row.total_amount
            }
            for row in query
        ]

        return jsonify({
            "ok": True,
            "count": len(result),
            "items": result
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# ============================================================
#  تقرير حركة صنف
# ============================================================
@reports_api.get("/item-movement/<int:item_id>")
@permission_required("inventory.view")
def report_item_movement(item_id):
    try:
        movements = (
            StockMovement.query
            .filter_by(item_id=item_id)
            .order_by(StockMovement.id.desc())
            .all()
        )

        return jsonify({
            "ok": True,
            "count": len(movements),
            "items": [m.to_dict() for m in movements]
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500