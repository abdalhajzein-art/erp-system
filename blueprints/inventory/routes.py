from flask import Blueprint, render_template, request, Response
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from models.items import Item
from models.warehouses import Warehouse

from .services import (
    get_inventory_report,
    export_inventory_csv,
    export_inventory_excel
)

bp = Blueprint("inventory", __name__, url_prefix="/inventory")


# ============================
#   صفحة تقرير المخزون
# ============================
@bp.route("/report", methods=["GET"])
@login_required
@permission_required("INVENTORY_VIEW")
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
@permission_required("INVENTORY_VIEW")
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
@permission_required("INVENTORY_VIEW")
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
#   API: بيانات تقرير المخزون (للـ Frontend)
# ============================================================
@bp.route("/report-data")
@login_required
@permission_required("INVENTORY_VIEW")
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
#   تصدير PDF (FPDF Engine الجديد)
# ============================================================
@bp.route("/report/pdf")
@login_required
@permission_required("INVENTORY_VIEW")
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

    # إنشاء PDF
    pdf = ReportPDF(
        title="تقرير المخزون",
        subtitle="تقرير صادر عن قسم المخزون"
    )

    summary_rows = [
        ("عدد الأصناف", len(report)),
        ("إجمالي قيمة المخزون", total_value),
    ]

    # -------------------------
    #   جدول المخزون
    # -------------------------
    headers = ["الصنف", "المستودع", "الكمية", "القيمة", "التاريخ"]
    widths  = [45, 40, 25, 30, 40]

    rows = []
    for r in report:

        # معالجة التاريخ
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