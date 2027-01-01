from flask import Blueprint, request, jsonify, Response
from rbac.middleware.access_control import permission_required
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

from modules.notifications.services.notifications_service import notify_inventory

from modules.inventory.services.inventory_service import (
    get_inventory_report,
    export_inventory_csv,
    export_inventory_excel
)
from modules.inventory.models.inventory_model import InventoryItem
from extensions import db

from io import BytesIO
from datetime import datetime

from modules.inventory.models.stock_movement_model import StockMovement
from modules.warehouses.models.warehouses_model import Warehouse
from modules.items.models.items_model import Item
from flask_login import current_user

bp = Blueprint("inventory_api", __name__, url_prefix="/api/inventory")

# ============================================================
# INVENTORY REPORT (JSON)
# ============================================================
@bp.get("/report")
@permission_required("inventory.view")
def api_inventory_report():

    filters = {
        "warehouse_id": request.args.get("warehouse_id") or None,
        "item_id": request.args.get("item_id") or None,
        "date_from": request.args.get("date_from") or None,
        "date_to": request.args.get("date_to") or None,
    }

    report, total_value = get_inventory_report(filters)

    return jsonify({
        "ok": True,
        "report": report,
        "total_value": total_value
    })


# ============================================================
# EXPORT CSV
# ============================================================
@bp.get("/report/csv")
@permission_required("inventory.view")
def api_inventory_csv():

    filters = {
        "warehouse_id": request.args.get("warehouse_id") or None,
        "item_id": request.args.get("item_id") or None,
        "date_from": request.args.get("date_from") or None,
        "date_to": request.args.get("date_to") or None,
    }

    csv_data = export_inventory_csv(filters)

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=inventory_report.csv"}
    )


# ============================================================
# EXPORT EXCEL
# ============================================================
@bp.get("/report/excel")
@permission_required("inventory.view")
def api_inventory_excel():

    filters = {
        "warehouse_id": request.args.get("warehouse_id") or None,
        "item_id": request.args.get("item_id") or None,
        "date_from": request.args.get("date_from") or None,
        "date_to": request.args.get("date_to") or None,
    }

    wb = export_inventory_excel(filters)

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return Response(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=inventory_report.xlsx"}
    )


# ============================================================
# EXPORT PDF
# ============================================================
@bp.get("/report/pdf")
@permission_required("inventory.view")
def api_inventory_pdf():

    from rbac.utils.pdf_engine import ReportPDF

    filters = {
        "warehouse_id": request.args.get("warehouse_id") or None,
        "item_id": request.args.get("item_id") or None,
        "date_from": request.args.get("date_from") or None,
        "date_to": request.args.get("date_to") or None,
    }

    report, total_value = get_inventory_report(filters)

    pdf = ReportPDF(
        title="تقرير المخزون",
        subtitle="تقرير صادر عن قسم المخزون"
    )

    summary_rows = [
        ("عدد الأصناف", len(report)),
        ("إجمالي قيمة المخزون", total_value),
    ]

    headers = ["الصنف", "المستودع", "الكمية", "القيمة", "التاريخ"]
    widths = [45, 40, 25, 30, 40]

    rows = []
    for r in report:

        if r.get("date"):
            date_str = r["date"].strftime("%d.%m.%Y")
            time_str = r["date"].strftime("%H:%M")
            full_date = f"{date_str} . {time_str}"
        else:
            full_date = "-"

        rows.append([
            r["item_name"],
            r["warehouse_name"],
            r["quantity"],
            f"{float(r['value']):.2f}",
            full_date,
        ])

    pdf.add_page()
    pdf.add_summary(summary_rows, datetime.now())
    pdf.add_table(headers, widths, rows)

    pdf_bytes = bytes(pdf.output(dest="S"))

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=inventory_report.pdf"}
    )


# ============================================================
# SINGLE ITEM INVENTORY (for testing)
# ============================================================
@bp.get("/item/<int:item_id>/<int:warehouse_id>")
@permission_required("inventory.view")
def api_inventory_single_item(item_id, warehouse_id):

    # AUTO-CREATE inventory record if missing
    inv = InventoryItem.query.filter_by(
        item_id=item_id,
        warehouse_id=warehouse_id
    ).first()

    if not inv:
        inv = InventoryItem(
            item_id=item_id,
            warehouse_id=warehouse_id,
            on_hand=0,
            reserved=0,
            incoming=0,
            min_quantity=0,
            tenant_id=None
        )
        db.session.add(inv)
        db.session.commit()

    filters = {
        "item_id": item_id,
        "warehouse_id": warehouse_id,
    }

    report, total_value = get_inventory_report(filters)

    row = report[0]

    return jsonify({
        "ok": True,
        "item_id": item_id,
        "warehouse_id": warehouse_id,
        "on_hand": row.get("quantity", 0),
        "incoming": row.get("incoming", 0),
        "reserved": row.get("reserved", 0),
        "value": row.get("value", 0),
    })


# ============================================================
# WAREHOUSES LIST (FOR INTELLIGENCE)
# ============================================================
@bp.get("/warehouses")
@permission_required("inventory.view")
def api_inventory_warehouses():

    from modules.warehouses.models.warehouses_model import Warehouse

    warehouses = Warehouse.query.all()

    return jsonify({
        "ok": True,
        "items": [
            {"id": w.id, "name": w.name, "is_archived": w.is_archived}
            for w in warehouses
        ]
    })


# ============================================================
# MOVEMENT: IN
# ============================================================
@bp.post("/movement/in")
@permission_required("inventory.edit")
def api_movement_in():
    data = request.json

    item_id = data.get("item_id")
    warehouse_id = data.get("warehouse_id")
    qty = data.get("quantity")
    supplier_id = data.get("supplier_id")
    ref_type = data.get("reference_type", "manual")
    ref_id = data.get("reference_id")

    try:
        OperationsCoordinator.apply_in(
            item_id=item_id,
            warehouse_id=warehouse_id,
            qty=qty,
            ref_type=ref_type,
            ref_id=ref_id,
            supplier_id=supplier_id,
            tenant_id=current_user.tenant_id,
            cost=data.get("unit_cost") or data.get("cost"),
        )
        db.session.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# MOVEMENT: OUT
# ============================================================
@bp.post("/movement/out")
@permission_required("inventory.edit")
def api_movement_out():
    data = request.json

    try:
        OperationsCoordinator.apply_out(
            item_id=data["item_id"],
            warehouse_id=data["warehouse_id"],
            qty=data["quantity"],
            ref_type=data.get("reference_type", "manual"),
            ref_id=data.get("reference_id"),
            tenant_id=current_user.tenant_id
        )
        db.session.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# MOVEMENT: RESERVE
# ============================================================
@bp.post("/movement/reserve")
@permission_required("inventory.edit")
def api_movement_reserve():
    data = request.json

    try:
        OperationsCoordinator.apply_rsv(
            item_id=data["item_id"],
            warehouse_id=data["warehouse_id"],
            qty=data["quantity"],
            ref_type=data.get("reference_type", "manual"),
            ref_id=data.get("reference_id"),
            tenant_id=current_user.tenant_id
        )
        db.session.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# MOVEMENT: UNRESERVE
# ============================================================
@bp.post("/movement/unreserve")
@permission_required("inventory.edit")
def api_movement_unreserve():
    data = request.json

    try:
        OperationsCoordinator.apply_urs(
            item_id=data["item_id"],
            warehouse_id=data["warehouse_id"],
            qty=data["quantity"],
            ref_type=data.get("reference_type", "manual"),
            ref_id=data.get("reference_id"),
            tenant_id=current_user.tenant_id
        )
        db.session.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# MOVEMENT: COMMIT
# ============================================================
@bp.post("/movement/commit")
@permission_required("inventory.edit")
def api_movement_commit():
    data = request.json

    try:
        OperationsCoordinator.apply_com(
            item_id=data["item_id"],
            warehouse_id=data["warehouse_id"],
            qty=data["quantity"],
            ref_type=data.get("reference_type", "manual"),
            ref_id=data.get("reference_id"),
            tenant_id=current_user.tenant_id
        )
        db.session.commit()
        return jsonify({"ok": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# TRANSFER ENGINE
# ============================================================
@classmethod
def apply_transfer(cls, item_id, from_warehouse_id, to_warehouse_id, qty, ref_type="TRANSFER", ref_id=None, note=None, tenant_id=None):

    # 1) OUT من المستودع المرسل
    out_movement = cls._apply_out(
        item_id=item_id,
        warehouse_id=from_warehouse_id,
        qty=qty,
        movement_type="TR_OUT",
        ref_type=ref_type,
        ref_id=ref_id,
        note=note,
        tenant_id=tenant_id
    )

    # 2) IN إلى المستودع المستلم
    in_movement = cls._apply_in(
        item_id=item_id,
        warehouse_id=to_warehouse_id,
        qty=qty,
        movement_type="TR_IN",
        ref_type=ref_type,
        ref_id=ref_id,
        supplier_id=None,   # 🔥 الحل هون
        note=note,
        tenant_id=tenant_id
    )

    return in_movement


# ============================================================
# UNIFIED INVENTORY OPERATION EXECUTOR
# ============================================================
@bp.post("/operations/execute")
@permission_required("stock.edit")
def api_inventory_execute():
    data = request.json or {}

    operation = data.get("operation")
    if not operation:
        return jsonify({"ok": False, "error": "Missing operation type"}), 400

    payload = {k: v for k, v in data.items() if k != "operation"}
    payload["tenant_id"] = current_user.tenant_id

    try:
        result = OperationsCoordinator.execute(operation, payload)
        db.session.commit()

        # 🔥 إشعار المخزون
        notify_inventory(operation, payload, result)

        details = {
            "operation": operation,
            "item_id": payload.get("item_id"),
            "warehouse_id": payload.get("warehouse_id"),
            "qty": payload.get("qty"),
            "current_qty": payload.get("current_qty"),
            "target_qty": payload.get("target_qty"),
            "movement_id": payload.get("movement_id"),
        }

        return jsonify({"ok": True, "details": details})

    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# MOVEMENTS LOG
# ============================================================
@bp.get("/movements")
@permission_required("inventory.view")
def api_inventory_movements():

    limit = int(request.args.get("limit", 50))
    operation = request.args.get("operation") or None
    warehouse_id = request.args.get("warehouse_id") or None
    item_query = request.args.get("item_query") or None
    date_from = request.args.get("date_from") or None
    date_to = request.args.get("date_to") or None

    q = db.session.query(
        StockMovement,
        Warehouse.name.label("warehouse_name"),
        Item.name.label("item_name"),
    ).join(
        Warehouse, Warehouse.id == StockMovement.warehouse_id
    ).join(
        Item, Item.id == StockMovement.item_id
    ).order_by(StockMovement.created_at.desc())

    if warehouse_id:
        q = q.filter(StockMovement.warehouse_id == warehouse_id)

    if item_query:
        q = q.filter(Item.name.ilike(f"%{item_query}%"))

    if date_from:
        q = q.filter(StockMovement.created_at >= date_from)
    if date_to:
        q = q.filter(StockMovement.created_at <= date_to)

    movements = q.limit(limit).all()

    items = []
    for mv, wh_name, item_name in movements:

        # ============================
        # حساب قابلية العكس
        # ============================
        existing_rev = StockMovement.query.filter_by(
            reference_type="REV",
            reference_id=mv.id,
            tenant_id=mv.tenant_id
        ).first()

        ALLOWED = {"IN", "OUT", "TR_IN", "TR_OUT"}

        can_reverse = (
            mv.movement_type in ALLOWED
            and not mv.movement_type.startswith("REV")
            and not mv.movement_type.startswith("ADJ")
            and not mv.movement_type.startswith("CORR")
            and not mv.movement_type.startswith("CC_")
            and mv.movement_type not in {"COM", "RSV", "URS"}
            and not existing_rev
        )

        items.append({
            "id": mv.id,
            "movement_type": mv.movement_type,
            "quantity": float(mv.quantity),
            "warehouse_name": wh_name,
            "item_name": item_name,
            "reference": mv.reference_type or "",
            "note": mv.note or "",
            "created_at": mv.created_at.strftime("%Y-%m-%d %H:%M"),
            "operation_code": None,
            "operation_label": None,

            # 🔥 الحقل الجديد
            "can_reverse": can_reverse,
        })

    return jsonify({"ok": True, "items": items})


# ============================================================
# ITEMS SEARCH (FOR INVENTORY OPERATIONS)
# ============================================================
@bp.get("/items/search")
@permission_required("inventory.view")
def api_inventory_items_search():
    from modules.items.models.items_model import Item

    q = request.args.get("q", "")
    if not q:
        return jsonify({"ok": True, "items": []})

    items = Item.query.filter(Item.name.ilike(f"%{q}%")).limit(20).all()

    return jsonify({
        "ok": True,
        "items": [
            {"id": i.id, "name": i.name}
            for i in items
        ]
    })


# ============================================================
# MOVEMENT: REVERSE (FINAL PROTECTED VERSION)
# ============================================================
@bp.post("/movements/reverse")
@permission_required("stock.edit")
def api_inventory_movement_reverse():
    from flask_login import current_user
    data = request.get_json() or {}
    movement_id = data.get("id")

    if not movement_id:
        return jsonify({"ok": False, "error": "Missing movement ID"}), 400

    mv = StockMovement.query.get(movement_id)
    if not mv:
        return jsonify({"ok": False, "error": "Movement not found"}), 404

    t = mv.movement_type

    # ============================
    # قانون العكس الاحترافي
    # ============================

    # 1) منع عكس حركة معكوسة
    if t.startswith("REV"):
        return jsonify({"ok": False, "error": "Cannot reverse a reversed movement"}), 400

    # 2) منع عكس ADJ / CORR / CC
    if t.startswith("ADJ") or t.startswith("CORR") or t.startswith("CC_"):
        return jsonify({"ok": False, "error": "This movement type cannot be reversed"}), 400

    # 3) منع عكس COM / RSV / URS
    if t in {"COM", "RSV", "URS"}:
        return jsonify({"ok": False, "error": "This movement type cannot be reversed"}), 400

    # 4) الأنواع المسموح عكسها فقط
    ALLOWED = {"IN", "OUT", "TR_IN", "TR_OUT"}
    if t not in ALLOWED:
        return jsonify({"ok": False, "error": "Movement type not eligible for reversal"}), 400

    # ============================
    # تنفيذ العكس الحقيقي (مع التينانت والسبب)
    # ============================
    try:
        OperationsCoordinator.reverse_movement(
            movement_id=movement_id,
            reason=data.get("reason") or "عكس حركة مخزون",
            tenant_id=current_user.tenant_id
        )

        db.session.commit()

        return jsonify({
            "ok": True,
            "original_id": movement_id
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "error": str(e)}), 500
        
# ============================================================
# INVENTORY HUB — TOP STATS
# ============================================================
@bp.get("/stats")
@permission_required("inventory.view")
def api_inventory_stats():

    # 1) عدد الأصناف
    items_count = InventoryItem.query.count()

    # 2) إجمالي المخزون (on_hand)
    total_stock = db.session.query(
        db.func.coalesce(db.func.sum(InventoryItem.on_hand), 0)
    ).scalar()

    # 3) حركات اليوم
    today = datetime.now().date()
    today_movements = StockMovement.query.filter(
        db.func.date(StockMovement.created_at) == today
    ).count()

    return jsonify({
        "ok": True,
        "total_stock": float(total_stock or 0),
        "items_count": items_count,
        "today_movements": today_movements
    })        