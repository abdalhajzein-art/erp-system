# ============================================================
#   One-Click Excel (.xlsx) / CSV Import Center
#   Imports Products (Items) & Customers directly into tenant DB
# ============================================================

import csv
import io
import re
from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.items.models.items_model import Item
from modules.customers.models.customers_model import Customer

import_bp = Blueprint(
    "import_center",
    __name__,
    url_prefix="/import",
    template_folder="../templates",
)


def _tid():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


def _read_rows(file_storage):
    filename = (file_storage.filename or "").lower()
    raw = file_storage.read()
    if filename.endswith(".xlsx"):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(h or "").strip().lower() for h in rows[0]]
        result = []
        for r in rows[1:]:
            if not any(v is not None and str(v).strip() != "" for v in r):
                continue
            result.append({headers[i]: ("" if i >= len(r) or r[i] is None else str(r[i]).strip()) for i in range(len(headers))})
        return result
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    return [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items()} for row in reader]


@import_bp.route("/")
@login_required
def index():
    return render_template("import_center/index.html")


@import_bp.route("/template/<kind>")
@login_required
def download_template(kind):
    if kind == "customers":
        body = "name,phone,email,address,notes\nعميل تجريبي,0500000000,client@example.com,الرياض,\n"
        fname = "customers_template.csv"
    else:
        body = "code,name,base_price,cost_price\nSKU-001,منتج تجريبي,100,70\n"
        fname = "items_template.csv"
    return Response(
        "\ufeff" + body,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


@import_bp.route("/items", methods=["POST"])
@login_required
def import_items():
    tenant_id = _tid()
    f = request.files.get("file")
    if not tenant_id or not f:
        flash("يرجى اختيار ملف CSV أو Excel.", "error")
        return redirect(url_for("import_center.index"))

    rows = _read_rows(f)
    added = 0
    skipped = 0
    for idx, row in enumerate(rows, start=1):
        name = row.get("name") or row.get("الاسم") or ""
        code = row.get("code") or row.get("sku") or row.get("الكود") or f"IMP-{tenant_id}-{idx}"
        if not name:
            skipped += 1
            continue
        if Item.query.filter_by(code=code).first():
            skipped += 1
            continue
        try:
            base_price = float(row.get("base_price") or row.get("price") or row.get("السعر") or 0)
        except ValueError:
            base_price = 0.0
        try:
            cost_price = float(row.get("cost_price") or row.get("cost") or row.get("التكلفة") or 0)
        except ValueError:
            cost_price = 0.0
        db.session.add(Item(
            tenant_id=tenant_id,
            name=name[:255],
            normalized_name=re.sub(r"\s+", " ", name.strip().lower())[:255],
            code=code[:120],
            type="product",
            status="active",
            base_price=base_price,
            cost_price=cost_price,
        ))
        added += 1

    db.session.commit()
    flash(f"اكتمل استيراد المنتجات: أُضيف {added} صنفاً، وتُخطّي {skipped}.", "success")
    return redirect(url_for("import_center.index"))


@import_bp.route("/customers", methods=["POST"])
@login_required
def import_customers():
    tenant_id = _tid()
    f = request.files.get("file")
    if not tenant_id or not f:
        flash("يرجى اختيار ملف CSV أو Excel.", "error")
        return redirect(url_for("import_center.index"))

    rows = _read_rows(f)
    added = 0
    skipped = 0
    for row in rows:
        name = row.get("name") or row.get("الاسم") or ""
        if not name:
            skipped += 1
            continue
        db.session.add(Customer(
            tenant_id=tenant_id,
            name=name[:150],
            phone=(row.get("phone") or row.get("الهاتف") or "")[:50],
            email=(row.get("email") or row.get("البريد") or "")[:255],
            address=(row.get("address") or row.get("العنوان") or "")[:255],
            notes=row.get("notes") or row.get("ملاحظات") or "",
            status="active",
        ))
        added += 1

    db.session.commit()
    flash(f"اكتمل استيراد العملاء: أُضيف {added} عميلاً، وتُخطّي {skipped}.", "success")
    return redirect(url_for("import_center.index"))
