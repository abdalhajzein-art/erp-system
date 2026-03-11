from flask import Blueprint, request, jsonify, render_template, send_file, Response
import json
import io

from .services import (
    list_customers,
    get_customer,
    create_customer,
    update_customer,
    delete_customer,
    list_timeline,
    add_timeline,
    update_timeline,
    delete_timeline,
    list_files,
    save_file,
    rename_file,
    delete_file,
    get_customer_report_data,
    archive_customer,
    restore_customer,
    list_archived_customers,
    list_customer_orders,
    transfer_orders_and_delete,   # النسخة الموحدة الجديدة
)

bp = Blueprint("customers", __name__, url_prefix="/customers")


# ============================================================
# LISTING PAGE
# ============================================================
@bp.get("/")
def index():
    return render_template("customers/index.html")


# ============================================================
# API: LIST
# ============================================================
@bp.get("/api/list")
def api_list_customers():
    filters = {
        "q": request.args.get("q", "").strip(),
        "types": request.args.get("types", ""),
        "dynamic": request.args.get("dynamic", "{}"),
        "date_from": request.args.get("date_from", ""),
        "date_to": request.args.get("date_to", ""),
        "status": request.args.get("status", ""),
        "tags": request.args.get("tags", ""),
        "city": request.args.get("city", ""),
        "last_contact": request.args.get("last_contact", ""),
        "has_files": request.args.get("has_files", ""),
    }

    try:
        filters["dynamic"] = json.loads(filters["dynamic"])
    except Exception:
        filters["dynamic"] = {}

    items = list_customers(filters)
    return jsonify({"ok": True, "items": items})


# ============================================================
# API: DETAILS
# ============================================================
@bp.get("/api/details/<int:customer_id>")
def api_customer_details(customer_id: int):
    data = get_customer(customer_id)
    if not data:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "customer": data})


# ============================================================
# API: CREATE
# ============================================================
@bp.post("/api/add")
def api_add_customer():
    data = request.get_json() or {}

    try:
        customer = create_customer(data)
        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# API: UPDATE
# ============================================================
@bp.put("/api/update/<int:customer_id>")
def api_update_customer(customer_id: int):
    data = request.get_json() or {}

    try:
        customer = update_customer(customer_id, data)
        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# API: DELETE CUSTOMER
# ============================================================
@bp.delete("/api/delete/<int:customer_id>")
def api_delete_customer(customer_id: int):
    result = delete_customer(customer_id)
    status_code = 200 if result.get("ok") else 400
    return jsonify(result), status_code


# ============================================================
# API: ARCHIVE CUSTOMER
# ============================================================
@bp.post("/api/archive/<int:customer_id>")
def api_archive_customer(customer_id: int):
    result = archive_customer(customer_id)
    status_code = 200 if result.get("ok") else 400
    return jsonify(result), status_code


# ============================================================
# API: RESTORE CUSTOMER
# ============================================================
@bp.post("/api/restore/<int:customer_id>")
def api_restore_customer(customer_id: int):
    result = restore_customer(customer_id)
    status_code = 200 if result.get("ok") else 400
    return jsonify(result), status_code


# ============================================================
# API: LIST ARCHIVED CUSTOMERS
# ============================================================
@bp.get("/api/archived")
def api_archived_customers():
    items = list_archived_customers()
    return jsonify({"ok": True, "items": items})


# ============================================================
# API: CUSTOMER ORDERS
# ============================================================
@bp.get("/api/<int:customer_id>/orders")
def api_customer_orders(customer_id: int):
    items = list_customer_orders(customer_id)
    return jsonify({"ok": True, "orders": items})


# ============================================================
# TIMELINE
# ============================================================
@bp.get("/api/<int:customer_id>/timeline")
def api_timeline(customer_id: int):
    items = list_timeline(customer_id)
    return jsonify({"ok": True, "items": items})


@bp.post("/api/<int:customer_id>/timeline")
def api_add_timeline_entry(customer_id: int):
    data = request.get_json() or {}
    item = add_timeline(customer_id, data)
    return jsonify({"ok": True, "item": item})


@bp.put("/api/<int:customer_id>/timeline/<int:note_id>")
def api_update_timeline_entry(customer_id: int, note_id: int):
    data = request.get_json() or {}

    try:
        item = update_timeline(customer_id, note_id, data)
        return jsonify({"ok": True, "item": item})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.delete("/api/<int:customer_id>/timeline/<int:note_id>")
def api_delete_timeline_entry(customer_id: int, note_id: int):
    delete_timeline(customer_id, note_id)
    return jsonify({"ok": True})


# ============================================================
# FILES
# ============================================================
@bp.get("/api/<int:customer_id>/files")
def api_get_files(customer_id: int):
    items = list_files(customer_id)
    return jsonify({"ok": True, "items": items})


@bp.post("/api/<int:customer_id>/files")
def api_upload_file(customer_id: int):
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "no_file"}), 400

    file = request.files["file"]
    file_data = save_file(customer_id, file)

    return jsonify({"ok": True, "file": file_data})


@bp.put("/api/<int:customer_id>/files/<int:file_id>")
def api_update_file(customer_id: int, file_id: int):
    data = request.get_json() or {}
    new_name = (data.get("name") or "").strip()

    try:
        file_data = rename_file(customer_id, file_id, new_name)
        return jsonify({"ok": True, "file": file_data})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.delete("/api/<int:customer_id>/files/<int:file_id>")
def api_delete_file(customer_id: int, file_id: int):
    delete_file(customer_id, file_id)
    return jsonify({"ok": True})


@bp.get("/api/file/<int:file_id>/download")
def api_download_file(file_id: int):
    from models.files import CustomerFile

    f = CustomerFile.query.get_or_404(file_id)

    return send_file(
        io.BytesIO(f.data),
        mimetype=f.mimetype,
        as_attachment=True,
        download_name=f.name,
    )


# ============================================================
# REPORT DATA API
# ============================================================
@bp.get("/<int:customer_id>/report-data")
def api_customer_report(customer_id: int):
    data = get_customer_report_data(customer_id)

    if not data:
        return jsonify({"ok": False, "error": "not_found"}), 404

    return jsonify({"ok": True, "report": data})


# ============================================================
# PDF — تقرير العمليات
# ============================================================
@bp.get("/<int:customer_id>/report/pdf")
def customer_single_pdf(customer_id):
    from utils.pdf_engine import ReportPDF
    from datetime import datetime

    data = get_customer_report_data(customer_id)
    if not data:
        return "Customer not found", 404

    pdf = ReportPDF(
        title=f"تقرير العميل — {data['customer_name']}",
        subtitle="تقرير العمليات"
    )

    pdf.add_page()

    summary_rows = [
        ("اسم العميل", data["customer_name"]),
        ("إجمالي المبيعات", data["total_sales"]),
        ("عدد الطلبات", data["orders_count"]),
        ("متوسط قيمة الطلب", data["avg_order"]),
        ("آخر طلب", data["last_order"] or "-"),
    ]

    pdf.add_summary(summary_rows, datetime.now())

    headers = ["رقم الطلب", "التاريخ", "الإجمالي", "الحالة"]
    rows = [
        [o["id"], o["date"], o["total"], o["status"]]
        for o in data.get("orders", [])
    ]

    widths = pdf.auto_column_widths(headers, rows)
    pdf.add_table(headers, widths, rows)

    pdf_bytes = bytes(pdf.output(dest="S"))

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=customer_report.pdf"}
    )


# ============================================================
# PDF — التقرير الشامل
# ============================================================
@bp.get("/<int:customer_id>/report/full-pdf")
def customer_full_pdf(customer_id):
    from utils.pdf_engine import ReportPDF
    from datetime import datetime

    data = get_customer_report_data(customer_id)
    if not data:
        return "Customer not found", 404

    pdf = ReportPDF(
        title=f"الملف الكامل للعميل — {data['customer_name']}",
        subtitle="Customer Profile Report"
    )

    pdf.add_page()

    # 1) Basic Info
    pdf.add_section_title("المعلومات الأساسية")
    basic = [
        ("الاسم", data["customer_name"]),
        ("الهاتف", data.get("phone", "-")),
        ("البريد", data.get("email", "-")),
        ("العنوان", data.get("address", "-")),
        ("الحالة", data.get("status", "-")),
        ("النوع", data.get("type", "-")),
        ("الوسوم", ", ".join(data.get("tags", [])) or "-"),
        ("الملاحظات", data.get("notes", "-")),
    ]
    pdf.add_summary(basic, datetime.now())

    # 2) Dynamic Fields
    pdf.add_section_title("الحقول الإضافية")
    dyn = data.get("dynamic_fields", {})
    if dyn:
        rows = [(k, v) for k, v in dyn.items()]
        pdf.add_summary(rows, datetime.now())
    else:
        pdf.add_paragraph("لا توجد حقول إضافية.")

    # 3) KPIs
    pdf.add_section_title("ملخص المبيعات")
    kpi = [
        ("إجمالي المبيعات", data["total_sales"]),
        ("عدد الطلبات", data["orders_count"]),
        ("متوسط قيمة الطلب", data["avg_order"]),
        ("آخر طلب", data["last_order"] or "-"),
    ]
    pdf.add_summary(kpi, datetime.now())

    # 4) Orders Table
    pdf.add_section_title("الطلبات")
    headers = ["رقم", "التاريخ", "الإجمالي", "الحالة"]
    rows = [
        [o["id"], o["date"], o["total"], o["status"]]
        for o in data.get("orders", [])
    ]
    widths = pdf.auto_column_widths(headers, rows)
    pdf.add_table(headers, widths, rows)

    # 5) Timeline
    pdf.add_section_title("سجل التواصل")
    timeline = data.get("timeline", [])
    if timeline:
        trows = [
            [t["created_at"], t["title"], t["text"]]
            for t in timeline
        ]
        twidths = pdf.auto_column_widths(["التاريخ", "العنوان", "النص"], trows)
        pdf.add_table(["التاريخ", "العنوان", "النص"], twidths, trows)
    else:
        pdf.add_paragraph("لا يوجد سجل تواصل.")

    # 6) Files
    pdf.add_section_title("الملفات")
    files = data.get("files", [])
    if files:
        frows = [
            [f["name"], f["size"], f["created_at"]]
            for f in files
        ]
        fwidths = pdf.auto_column_widths(["الاسم", "الحجم", "التاريخ"], frows)
        pdf.add_table(["الاسم", "الحجم", "التاريخ"], fwidths, frows)
    else:
        pdf.add_paragraph("لا توجد ملفات.")

    pdf_bytes = bytes(pdf.output(dest="S"))

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=customer_full_profile.pdf"}
    )


# ============================================================
# TEMPLATE FOR MODAL
# ============================================================
@bp.get("/details-modal-template")
def details_modal_template():
    return render_template("customers/details_modal.html")


# ============================================================
# API: TRANSFER ORDERS + ARCHIVE (FINAL VERSION)
# ============================================================
@bp.post("/api/transfer-orders-and-delete/<int:customer_id>")
def api_transfer_orders_and_delete(customer_id):
    data = request.get_json() or {}
    new_customer_id = data.get("new_customer_id")

    if not new_customer_id:
        return jsonify({"ok": False, "error": "new_customer_required"}), 400

    result = transfer_orders_and_delete(customer_id, new_customer_id)

    status_code = 200 if result.get("ok") else 400
    return jsonify(result), status_code


# ============================================================
# API: TRANSFERS LOG
# ============================================================
@bp.get("/api/transfers-log")
def api_transfers_log():
    from models.customers import CustomerTransferLog, Customer

    logs = CustomerTransferLog.query.order_by(
        CustomerTransferLog.created_at.desc()
    ).all()

    result = []
    for log in logs:
        old_c = Customer.query.get(log.old_customer_id)
        new_c = Customer.query.get(log.new_customer_id)

        result.append({
            "id": log.id,
            "old_customer_id": log.old_customer_id,
            "old_customer_name": old_c.name if old_c else "—",
            "new_customer_id": log.new_customer_id,
            "new_customer_name": new_c.name if new_c else "—",
            "orders_count": log.orders_count,
            "created_at": log.created_at.strftime("%Y-%m-%d %H:%M"),
        })

    return jsonify({"ok": True, "items": result})
    
@bp.route("/<int:customer_id>/timeline")
def customer_timeline_page(customer_id):
    return render_template("customers/timeline.html", customer_id=customer_id)    