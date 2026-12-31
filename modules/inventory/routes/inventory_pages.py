from flask import Blueprint, render_template, request, Response, redirect, url_for, flash
from flask_login import login_required
from rbac.middleware.access_control import permission_required

from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse

from modules.inventory.services.inventory_service import (
    get_inventory_report,
    export_inventory_csv,
    export_inventory_excel
)

bp = Blueprint(
    "inventory",
    __name__,
    url_prefix="/inventory",
    template_folder="../templates/inventory",
    static_folder="../static/inventory",
    static_url_path="/static/inventory"
)

# ============================
#   صفحة تقرير المخزون
# ============================
@bp.route("/report", methods=["GET"])
@login_required
@permission_required("inventory.view")
def report():

    warehouse_id = request.args.get("warehouse_id")
    item_id = request.args.get("item_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "warehouse_id": warehouse_id or None,
        "item_id": item_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    report, total_value = get_inventory_report(filters)

    items = Item.query.all()
    warehouses = Warehouse.query.all()

    return render_template(
        "inventory/report.html",
        report=report,
        total_value=total_value,
        items=items,
        warehouses=warehouses,
        selected_item=item_id,
        selected_warehouse=warehouse_id,
        date_from=date_from,
        date_to=date_to,
    )

# ============================
#   تصدير CSV
# ============================
@bp.route("/report/export_csv")
@login_required
@permission_required("inventory.view")
def export_csv():

    warehouse_id = request.args.get("warehouse_id")
    item_id = request.args.get("item_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "warehouse_id": warehouse_id or None,
        "item_id": item_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    csv_data = export_inventory_csv(filters)

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=inventory_report.csv"}
    )

# ============================
#   تصدير Excel
# ============================
@bp.route("/report/export_excel")
@login_required
@permission_required("inventory.view")
def export_excel():

    warehouse_id = request.args.get("warehouse_id")
    item_id = request.args.get("item_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "warehouse_id": warehouse_id or None,
        "item_id": item_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    wb = export_inventory_excel(filters)

    from io import BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return Response(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=inventory_report.xlsx"}
    )

# ============================================================
#   API: بيانات تقرير المخزون
# ============================================================
@bp.route("/report-data")
@login_required
@permission_required("inventory.view")
def inventory_report_data():

    warehouse_id = request.args.get("warehouse_id")
    item_id = request.args.get("item_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "warehouse_id": warehouse_id or None,
        "item_id": item_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    report, total_value = get_inventory_report(filters)

    return {
        "ok": True,
        "report": report,
        "total_value": total_value
    }

# ============================================================
#   تصدير PDF
# ============================================================
@bp.route("/report/pdf")
@login_required
@permission_required("inventory.view")
def export_pdf():
    print(">>> EXPORTING INVENTORY PDF USING NEW FPDF ENGINE")

    from utils.pdf_engine import ReportPDF
    from datetime import datetime

    warehouse_id = request.args.get("warehouse_id")
    item_id = request.args.get("item_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "warehouse_id": warehouse_id or None,
        "item_id": item_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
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
    widths  = [45, 40, 25, 30, 40]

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

    pdf_bytes = pdf.output(dest="S")

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=inventory_report.pdf"}
    )

# ============================================================
#   Intelligence Hub Pages
# ============================================================

def _render_intel(page):
    return render_template(f"inventory_hub/intelligence/sections/{page}.html")

@bp.route("/intelligence/<page>")
@login_required
@permission_required("inventory.view")
def intelligence_page(page):
    return _render_intel(page)

# ============================================================
#   صفحة الجرد (Adjust)
# ============================================================
@bp.route("/adjust", methods=["GET"])
@login_required
@permission_required("inventory.edit")
def adjust_page():
    from modules.inventory.models.inventory_model import InventoryItem
    items = Item.query.all()
    warehouses = Warehouse.query.all()
    inventory_items = InventoryItem.query.join(Item, Item.id == InventoryItem.item_id).order_by(Item.name).all()
    return render_template("inventory/adjust.html", products=items, warehouses=warehouses, inventory_items=inventory_items)

# ============================================================
#   تنفيذ الجرد (Adjust Apply)
# ============================================================
@bp.route("/adjust/apply", methods=["POST"])
@login_required
@permission_required("inventory.edit")
def adjust_apply():
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
    from modules.inventory.models.inventory_model import InventoryItem
    from extensions import db

    item_id = int(request.form.get("item_id"))
    warehouse_id = int(request.form.get("warehouse_id"))
    actual_qty = float(request.form.get("actual_qty"))

    inv = InventoryItem.query.filter_by(item_id=item_id, warehouse_id=warehouse_id).first()
    old_qty = inv.on_hand if inv else 0

    diff = actual_qty - old_qty

    try:
        if diff > 0:
            OperationsCoordinator.apply_in(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=diff,
                ref_type="ADJUST",
                ref_id=None
            )
        elif diff < 0:
            OperationsCoordinator.apply_out(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=abs(diff),
                ref_type="ADJUST",
                ref_id=None
            )

        db.session.commit()
        flash("تم تنفيذ الجرد بنجاح", "success")

    except Exception as e:
        db.session.rollback()
        flash("حدث خطأ أثناء تنفيذ الجرد", "error")

    return redirect(url_for("inventory.adjust_page"))

# ============================================================
#   صفحة التصحيح (Correct)
# ============================================================
@bp.route("/correct", methods=["GET"])
@login_required
@permission_required("inventory.edit")
def correct_page():
    items = Item.query.all()
    warehouses = Warehouse.query.all()
    from modules.inventory.models.inventory_model import InventoryItem
    inventory_items = InventoryItem.query.join(Item, Item.id == InventoryItem.item_id).order_by(Item.name).all()
    return render_template("inventory/correct.html", products=items, warehouses=warehouses, inventory_items=inventory_items)

# ============================================================
#   تنفيذ التصحيح (Correct Apply)
# ============================================================
@bp.route("/correct/apply", methods=["POST"])
@login_required
@permission_required("inventory.edit")
def correct_apply():
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
    from modules.inventory.models.inventory_model import InventoryItem
    from extensions import db

    item_id = int(request.form.get("item_id"))
    warehouse_id = int(request.form.get("warehouse_id"))
    new_qty = float(request.form.get("new_qty"))

    inv = InventoryItem.query.filter_by(item_id=item_id, warehouse_id=warehouse_id).first()
    old_qty = inv.on_hand if inv else 0

    diff = new_qty - old_qty

    try:
        if diff > 0:
            OperationsCoordinator.apply_in(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=diff,
                ref_type="CORRECT",
                ref_id=None
            )
        elif diff < 0:
            OperationsCoordinator.apply_out(
                item_id=item_id,
                warehouse_id=warehouse_id,
                qty=abs(diff),
                ref_type="CORRECT",
                ref_id=None
            )

        db.session.commit()
        flash("تم تصحيح الكمية بنجاح", "success")

    except Exception as e:
        db.session.rollback()
        flash("حدث خطأ أثناء التصحيح", "error")

    return redirect(url_for("inventory.correct_page"))