from flask import Blueprint, request, jsonify, send_file, Response
import json
import io

from utils.access_control import require_auth, permission_required

from blueprints.customers.services import (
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
    transfer_orders_and_delete,
)

bp = Blueprint("customers_api", __name__, url_prefix="/api/customers")


# ============================================================
# LIST CUSTOMERS
# ============================================================
@bp.get("")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_list():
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
# GET CUSTOMER DETAILS
# ============================================================
@bp.get("/<int:customer_id>")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_details(customer_id):
    data = get_customer(customer_id)
    if not data:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "customer": data})


# ============================================================
# CREATE CUSTOMER
# ============================================================
@bp.post("")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_create():
    data = request.get_json() or {}

    try:
        customer = create_customer(data)
        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# UPDATE CUSTOMER
# ============================================================
@bp.put("/<int:customer_id>")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_update(customer_id):
    data = request.get_json() or {}

    try:
        customer = update_customer(customer_id, data)
        return jsonify({"ok": True, "customer": customer})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# DELETE CUSTOMER
# ============================================================
@bp.delete("/<int:customer_id>")
@require_auth
@permission_required("CUSTOMERS_DELETE")
def api_delete(customer_id):
    result = delete_customer(customer_id)
    status_code = 200 if result.get("ok") else 400
    return jsonify(result), status_code


# ============================================================
# ARCHIVE CUSTOMER
# ============================================================
@bp.post("/<int:customer_id>/archive")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_archive(customer_id):
    result = archive_customer(customer_id)
    return jsonify(result), 200 if result.get("ok") else 400


# ============================================================
# RESTORE CUSTOMER
# ============================================================
@bp.post("/<int:customer_id>/restore")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_restore(customer_id):
    result = restore_customer(customer_id)
    return jsonify(result), 200 if result.get("ok") else 400


# ============================================================
# LIST ARCHIVED CUSTOMERS
# ============================================================
@bp.get("/archived")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_archived():
    items = list_archived_customers()
    return jsonify({"ok": True, "items": items})


# ============================================================
# CUSTOMER ORDERS
# ============================================================
@bp.get("/<int:customer_id>/orders")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_orders(customer_id):
    items = list_customer_orders(customer_id)
    return jsonify({"ok": True, "orders": items})


# ============================================================
# TIMELINE CRUD
# ============================================================
@bp.get("/<int:customer_id>/timeline")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_timeline(customer_id):
    items = list_timeline(customer_id)
    return jsonify({"ok": True, "items": items})


@bp.post("/<int:customer_id>/timeline")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_add_timeline(customer_id):
    data = request.get_json() or {}
    item = add_timeline(customer_id, data)
    return jsonify({"ok": True, "item": item})


@bp.put("/<int:customer_id>/timeline/<int:note_id>")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_update_timeline(customer_id, note_id):
    data = request.get_json() or {}

    try:
        item = update_timeline(customer_id, note_id, data)
        return jsonify({"ok": True, "item": item})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.delete("/<int:customer_id>/timeline/<int:note_id>")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_delete_timeline(customer_id, note_id):
    delete_timeline(customer_id, note_id)
    return jsonify({"ok": True})


# ============================================================
# FILES CRUD
# ============================================================
@bp.get("/<int:customer_id>/files")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_files(customer_id):
    items = list_files(customer_id)
    return jsonify({"ok": True, "items": items})


@bp.post("/<int:customer_id>/files")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_upload(customer_id):
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "no_file"}), 400

    file = request.files["file"]
    file_data = save_file(customer_id, file)

    return jsonify({"ok": True, "file": file_data})


@bp.put("/<int:customer_id>/files/<int:file_id>")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_rename_file(customer_id, file_id):
    data = request.get_json() or {}
    new_name = (data.get("name") or "").strip()

    try:
        file_data = rename_file(customer_id, file_id, new_name)
        return jsonify({"ok": True, "file": file_data})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.delete("/<int:customer_id>/files/<int:file_id>")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_delete_file(customer_id, file_id):
    delete_file(customer_id, file_id)
    return jsonify({"ok": True})


@bp.get("/files/<int:file_id>/download")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_download(file_id):
    from models.files import CustomerFile

    f = CustomerFile.query.get_or_404(file_id)

    return send_file(
        io.BytesIO(f.data),
        mimetype=f.mimetype,
        as_attachment=True,
        download_name=f.name,
    )


# ============================================================
# REPORT DATA
# ============================================================
@bp.get("/<int:customer_id>/report")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_report(customer_id):
    data = get_customer_report_data(customer_id)

    if not data:
        return jsonify({"ok": False, "error": "not_found"}), 404

    return jsonify({"ok": True, "report": data})


# ============================================================
# PDF EXPORT
# ============================================================
@bp.get("/<int:customer_id>/report/pdf")
@require_auth
@permission_required("CUSTOMERS_VIEW")
def api_report_pdf(customer_id):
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
# TRANSFER ORDERS + DELETE
# ============================================================
@bp.post("/<int:customer_id>/transfer")
@require_auth
@permission_required("CUSTOMERS_EDIT")
def api_transfer(customer_id):
    data = request.get_json() or {}
    new_customer_id = data.get("new_customer_id")

    if not new_customer_id:
        return jsonify({"ok": False, "error": "new_customer_required"}), 400

    result = transfer_orders_and_delete(customer_id, new_customer_id)

    return jsonify(result), 200 if result.get("ok") else 400


# ============================================================
# TRANSFERS LOG
# ============================================================
@bp.get("/transfers-log")
@require_auth
@permission_required("CUSTOMERS_VIEW")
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