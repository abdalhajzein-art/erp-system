from flask import Blueprint, request, jsonify, send_file
from utils.access_control import require_auth, permission_required

from models.suppliers import Supplier
from blueprints.expenses.services import (
    list_expenses,
    get_expense,
    create_expense,
    update_expense,
    delete_expense,
    list_expenses_report,
)

from io import BytesIO
from datetime import datetime

bp = Blueprint("expenses_api", __name__, url_prefix="/api/expenses")


# ============================================================
# LIST EXPENSES
# ============================================================
@bp.get("")
@require_auth
@permission_required("EXPENSES_VIEW")
def api_list_expenses():
    expenses = list_expenses()
    data = []

    for e in expenses:
        data.append({
            "id": e.id,
            "date": e.date.strftime("%Y-%m-%d"),
            "category": e.category,
            "supplier": e.supplier.name if e.supplier else "-",
            "amount": e.amount,
            "notes": e.notes or ""
        })

    return jsonify({"ok": True, "items": data})


# ============================================================
# CREATE EXPENSE
# ============================================================
@bp.post("")
@require_auth
@permission_required("EXPENSES_ADD")
def api_create_expense():
    data = request.get_json() or {}

    try:
        new_id = create_expense(data)
        return jsonify({"ok": True, "expense": {"id": new_id}})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# GET EXPENSE DETAILS
# ============================================================
@bp.get("/<int:expense_id>")
@require_auth
@permission_required("EXPENSES_VIEW")
def api_expense_details(expense_id):
    e = get_expense(expense_id)

    if not e:
        return jsonify({"ok": False, "error": "not_found"}), 404

    return jsonify({
        "ok": True,
        "expense": {
            "id": e.id,
            "amount": e.amount,
            "category": e.category,
            "supplier_id": e.supplier_id,
            "supplier": e.supplier.name if e.supplier else "-",
            "notes": e.notes or "",
            "date": e.date.strftime("%Y-%m-%d"),
        }
    })


# ============================================================
# UPDATE EXPENSE
# ============================================================
@bp.put("/<int:expense_id>")
@require_auth
@permission_required("EXPENSES_EDIT")
def api_update_expense(expense_id):
    data = request.get_json() or {}

    try:
        update_expense(expense_id, data)
        return jsonify({"ok": True, "expense": {"id": expense_id}})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# DELETE EXPENSE
# ============================================================
@bp.delete("/<int:expense_id>")
@require_auth
@permission_required("EXPENSES_DELETE")
def api_delete_expense(expense_id):
    try:
        delete_expense(expense_id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# EXPENSES REPORT (JSON)
# ============================================================
@bp.get("/report")
@require_auth
@permission_required("EXPENSES_VIEW")
def api_expenses_report():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    category = request.args.get("category")
    supplier_id = request.args.get("supplier_id")

    expenses, total = list_expenses_report(
        start_date=start_date,
        end_date=end_date,
        category=category,
        supplier_id=supplier_id,
    )

    data = []
    for e in expenses:
        data.append({
            "id": e.id,
            "date": e.date.strftime("%Y-%m-%d"),
            "category": e.category,
            "supplier": e.supplier.name if e.supplier else "-",
            "amount": e.amount,
            "notes": e.notes or ""
        })

    return jsonify({
        "ok": True,
        "report": data,
        "total": total
    })


# ============================================================
# EXPENSES REPORT PDF
# ============================================================
@bp.get("/report/pdf")
@require_auth
@permission_required("EXPENSES_VIEW")
def api_expenses_report_pdf():

    from utils.pdf_engine import ReportPDF

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    category = request.args.get("category")
    supplier_id = request.args.get("supplier_id")

    expenses, total = list_expenses_report(
        start_date=start_date,
        end_date=end_date,
        category=category,
        supplier_id=supplier_id,
    )

    pdf = ReportPDF(
        title="تقرير المصاريف",
        subtitle="حسب الفلاتر الحالية"
    )
    pdf.add_page()

    summary_rows = [
        ("إجمالي المصاريف", f"{total:,.2f} ريال"),
        ("عدد العمليات", len(expenses)),
    ]

    if start_date:
        summary_rows.append(("من تاريخ", start_date))
    if end_date:
        summary_rows.append(("إلى تاريخ", end_date))
    if category:
        summary_rows.append(("التصنيف", category))

    pdf.add_summary(summary_rows, datetime.now())

    headers = ["التاريخ", "التصنيف", "المورد", "المبلغ", "ملاحظات"]
    rows = [
        [
            e.date.strftime("%Y-%m-%d"),
            e.category,
            e.supplier.name if e.supplier else "-",
            f"{e.amount:,.2f}",
            e.notes or "",
        ]
        for e in expenses
    ]

    widths = pdf.auto_column_widths(headers, rows)
    pdf.add_section_title("تفاصيل المصاريف")
    pdf.add_table(headers, widths, rows)

    buffer = BytesIO()
    buffer.write(pdf.output(dest="S"))
    buffer.seek(0)

    filename = f"expenses_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"

    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf"
    )