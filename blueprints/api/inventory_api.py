from flask import Blueprint, request, jsonify, Response, send_file
from utils.access_control import require_auth, permission_required

from blueprints.inventory.services import (
    get_inventory_report,
    export_inventory_csv,
    export_inventory_excel
)

from io import BytesIO
from datetime import datetime

bp = Blueprint("inventory_api", __name__, url_prefix="/api/inventory")


# ============================================================
# INVENTORY REPORT (JSON)
# ============================================================
@bp.get("/report")
@require_auth
@permission_required("INVENTORY_VIEW")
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
@require_auth
@permission_required("INVENTORY_VIEW")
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
@require_auth
@permission_required("INVENTORY_VIEW")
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
@require_auth
@permission_required("INVENTORY_VIEW")
def api_inventory_pdf():

    from utils.pdf_engine import ReportPDF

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

    pdf_bytes = bytes(pdf.output(dest="S"))

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=inventory_report.pdf"}
    )