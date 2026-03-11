from flask import Blueprint, render_template, request, redirect, url_for, flash, Response, jsonify
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from .services import (
    list_suppliers,
    get_supplier,
    create_supplier,
    update_supplier,
    delete_supplier,
    get_suppliers_report,
    get_supplier_last_orders,
    get_supplier_top_items,
    get_supplier_warehouses,
    get_supplier_stats
)

bp = Blueprint("suppliers", __name__, url_prefix="/suppliers")


# ============================================================
# 1) صفحات العرض الأساسية
# ============================================================

@bp.get("/")
@login_required
@permission_required("SUPPLIERS_VIEW")
def index():
    suppliers = list_suppliers()
    return render_template("suppliers/index.html", suppliers=suppliers)


@bp.get("/view/<int:supplier_id>")
@login_required
@permission_required("SUPPLIERS_VIEW")
def view(supplier_id):
    supplier = get_supplier(supplier_id)
    return render_template("suppliers/view.html", supplier=supplier)


# ============================================================
# 2) إضافة مورد
# ============================================================

@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("SUPPLIERS_ADD")
def add():
    if request.method == "POST":
        data = {
            "name": request.form.get("name"),
            "company": request.form.get("company"),
            "phone": request.form.get("phone"),
            "email": request.form.get("email"),
            "address": request.form.get("address"),
            "tax_number": request.form.get("tax_number"),
            "notes": request.form.get("notes"),
        }

        try:
            create_supplier(data)
            flash("تم إضافة المورد بنجاح", "success")
            return redirect(url_for("suppliers.index"))
        except Exception:
            flash("اسم المورد مطلوب", "error")
            return redirect(url_for("suppliers.add"))

    return render_template("suppliers/add.html")


# ============================================================
# 3) تعديل مورد
# ============================================================

@bp.get("/edit/<int:supplier_id>")
@login_required
@permission_required("SUPPLIERS_EDIT")
def edit(supplier_id):
    supplier = get_supplier(supplier_id)
    return render_template("suppliers/edit.html", supplier=supplier)


@bp.post("/update/<int:supplier_id>")
@login_required
@permission_required("SUPPLIERS_EDIT")
def update_supplier_route(supplier_id):
    data = {
        "name": request.form.get("name"),
        "company": request.form.get("company"),
        "phone": request.form.get("phone"),
        "email": request.form.get("email"),
        "address": request.form.get("address"),
        "tax_number": request.form.get("tax_number"),
        "notes": request.form.get("notes"),
    }

    try:
        update_supplier(supplier_id, data)
        flash("تم تحديث بيانات المورد", "success")
        return redirect(url_for("suppliers.index"))
    except Exception:
        flash("اسم المورد مطلوب", "error")
        return redirect(url_for("suppliers.edit", supplier_id=supplier_id))


# ============================================================
# 4) حذف مورد
# ============================================================

@bp.post("/delete/<int:supplier_id>")
@login_required
@permission_required("SUPPLIERS_DELETE")
def delete_supplier_route(supplier_id):
    try:
        delete_supplier(supplier_id)
        flash("تم حذف المورد", "success")
    except Exception:
        flash("حدث خطأ أثناء الحذف", "error")

    return redirect(url_for("suppliers.index"))


# ============================================================
# 5) API Helpers
# ============================================================

def supplier_to_dict(s):
    if not s:
        return None

    return {
        "id": s.id,
        "name": s.name,
        "company": s.company,
        "phone": s.phone,
        "email": s.email,
        "address": s.address,
        "tax_number": s.tax_number,
        "notes": s.notes,
    }


# ============================================================
# 6) API — LIST
# ============================================================

@bp.get("/api/list")
def api_list_suppliers():
    items = list_suppliers()
    items = [supplier_to_dict(s) for s in items]
    return {"ok": True, "items": items}


# ============================================================
# 7) API — DETAILS
# ============================================================

@bp.get("/api/details/<int:supplier_id>")
def api_supplier_details(supplier_id):
    supplier = get_supplier(supplier_id)
    supplier = supplier_to_dict(supplier)
    return {"ok": True, "supplier": supplier}


# ============================================================
# 8) API — STATS
# ============================================================

@bp.get("/api/stats/<int:supplier_id>")
def api_supplier_stats(supplier_id):
    data = get_supplier_stats(supplier_id)
    return {"ok": True, "stats": data}


# ============================================================
# 9) API — LAST ORDERS
# ============================================================

@bp.get("/api/last-orders/<int:supplier_id>")
def api_supplier_last_orders(supplier_id):
    data = get_supplier_last_orders(supplier_id)
    return {"ok": True, "orders": data}


# ============================================================
# 10) API — TOP ITEMS
# ============================================================

@bp.get("/api/top-items/<int:supplier_id>")
def api_supplier_top_items(supplier_id):
    data = get_supplier_top_items(supplier_id)
    return {"ok": True, "items": data}


# ============================================================
# 11) API — WAREHOUSES
# ============================================================

@bp.get("/api/warehouses/<int:supplier_id>")
def api_supplier_warehouses(supplier_id):
    data = get_supplier_warehouses(supplier_id)
    return {"ok": True, "warehouses": data}


# ============================================================
# 12) API — ADD (قديم)
# ============================================================

@bp.post("/api/add")
def api_add_supplier():
    data = request.get_json() or {}

    try:
        supplier_id = create_supplier(data)
        return {"ok": True, "supplier": supplier_id}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
# 13) API — CREATE (جديد)
# ============================================================

@bp.post("/api/create")
def api_create_supplier_alias():
    from models.suppliers import Supplier
    from extensions import db
    from datetime import datetime

    data = request.get_json() or {}

    name = (data.get("name") or "").strip()
    company = (data.get("company") or "").strip()
    phone = (data.get("phone") or "").strip()
    email = (data.get("email") or "").strip()
    address = (data.get("address") or "").strip()
    tax_number = (data.get("tax_number") or "").strip()
    notes = (data.get("notes") or "").strip()

    if not name:
        return {"ok": False, "error": "اسم المورد مطلوب"}, 400

    existing = Supplier.query.filter_by(name=name).first()
    if existing:
        return {
            "ok": True,
            "duplicate": True,
            "supplier": supplier_to_dict(existing)
        }

    supplier = Supplier(
        name=name,
        company=company,
        phone=phone,
        email=email,
        address=address,
        tax_number=tax_number,
        notes=notes,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.session.add(supplier)
    db.session.commit()

    return {"ok": True, "supplier": supplier_to_dict(supplier)}


# ============================================================
# 14) API — UPDATE
# ============================================================

@bp.put("/api/update/<int:supplier_id>")
def api_update_supplier(supplier_id):
    data = request.get_json() or {}

    try:
        update_supplier(supplier_id, data)
        return {"ok": True, "supplier": supplier_id}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
# 15) API — DELETE
# ============================================================

@bp.delete("/api/delete/<int:supplier_id>")
def api_delete_supplier(supplier_id):
    try:
        delete_supplier(supplier_id)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
# 16) تقرير الموردين — صفحة
# ============================================================

@bp.get("/report")
@login_required
@permission_required("SUPPLIERS_VIEW")
def suppliers_report_page():

    name = request.args.get("name")
    company = request.args.get("company")
    phone = request.args.get("phone")

    filters = {
        "name": name or None,
        "company": company or None,
        "phone": phone or None,
    }

    report = get_suppliers_report(filters)

    return render_template(
        "suppliers/report.html",
        report=report,
        selected_name=name,
        selected_company=company,
        selected_phone=phone,
    )


# ============================================================
# 17) تقرير الموردين — API
# ============================================================

@bp.get("/report-data")
@login_required
@permission_required("SUPPLIERS_VIEW")
def suppliers_report_data():

    name = request.args.get("name")
    company = request.args.get("company")
    phone = request.args.get("phone")

    filters = {
        "name": name or None,
        "company": company or None,
        "phone": phone or None,
    }

    report = get_suppliers_report(filters)

    return {"ok": True, "report": report}


# ============================================================
# 18) PDF Export
# ============================================================

@bp.get("/report/pdf")
@login_required
@permission_required("SUPPLIERS_VIEW")
def export_pdf():
    print(">>> EXPORTING SUPPLIERS PDF USING NEW FPDF ENGINE")

    from utils.pdf_engine import ReportPDF
    from datetime import datetime

    name = request.args.get("name")
    company = request.args.get("company")
    phone = request.args.get("phone")

    filters = {
        "name": name or None,
        "company": company or None,
        "phone": phone or None,
    }

    report = get_suppliers_report(filters)

    pdf = ReportPDF(
        title="تقرير الموردين",
        subtitle="تقرير صادر عن قسم المشتريات"
    )

    summary_rows = [
        ("عدد الموردين", len(report)),
        ("عدد الشركات", len({r['company'] for r in report if r['company']})),
        ("عدد أرقام الهواتف", len({r['phone'] for r in report if r['phone']})),
    ]

    headers = ["الاسم", "الشركة", "الهاتف", "البريد", "العنوان", "الرقم الضريبي"]

    rows = []
    for r in report:
        rows.append([
            r["name"],
            r["company"] or "-",
            r["phone"] or "-",
            r["email"] or "-",
            r["address"] or "-",
            r["tax_number"] or "-",
        ])

    pdf.add_page()
    pdf.add_summary(summary_rows, datetime.now())

    widths = pdf.auto_column_widths(headers, rows)
    pdf.add_table(headers, widths, rows)

    pdf_bytes = bytes(pdf.output(dest="S"))

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=suppliers_report.pdf"}
    )


# ============================================================
# 19) API — SEARCH
# ============================================================

@bp.get("/search")
@login_required
@permission_required("SUPPLIERS_VIEW")
def search_suppliers():
    q = request.args.get("q", "").strip()

    from models.suppliers import Supplier

    if q == "":
        suppliers = Supplier.query.order_by(Supplier.name).limit(20).all()
    else:
        q_like = f"%{q}%"
        suppliers = Supplier.query.filter(
            (Supplier.name.ilike(q_like)) |
            (Supplier.company.ilike(q_like)) |
            (Supplier.phone.ilike(q_like)) |
            (Supplier.tax_number.ilike(q_like))
        ).order_by(Supplier.name).limit(20).all()

    items = [
        {
            "id": s.id,
            "name": s.name or "",
            "company": s.company or "",
            "phone": s.phone or "",
            "tax_number": s.tax_number or ""
        }
        for s in suppliers
    ]

    if not items:
        items = [{
            "id": 0,
            "name": "لا توجد نتائج",
            "company": "",
            "phone": "",
            "tax_number": ""
        }]

    return {"ok": True, "items": items}


# ============================================================
# 20) API — UPDATE (Global Edit Modal)
# ============================================================

@bp.post("/api/update-full/<int:supplier_id>")
def api_update_supplier_full(supplier_id):
    from models.suppliers import Supplier
    from extensions import db

    data = request.get_json() or {}

    supplier = Supplier.query.get(supplier_id)
    if not supplier:
        return jsonify({"ok": False, "error": "Supplier not found"}), 404

    supplier.name = data.get("name", supplier.name)
    supplier.phone = data.get("phone", supplier.phone)

    db.session.commit()

    return jsonify({"ok": True})