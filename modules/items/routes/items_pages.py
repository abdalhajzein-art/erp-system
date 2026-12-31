from flask import Blueprint, render_template, request, redirect, url_for, Response, g, session
from flask_login import current_user
from flask_login import login_required
from rbac.middleware.access_control import permission_required

from modules.items.models.items_model import Item
from modules.items.services.core.items_service import items_service
from modules.items.services.report.report_service import get_items_report

from datetime import datetime

bp = Blueprint(
    "items",
    __name__,
    url_prefix="/items",
    template_folder="../templates/items"
)

# ============================
# HELPERS
# ============================

def smart_column_widths(headers, rows, max_width=190, min_width=20):
    if not rows:
        col_count = len(headers)
        base = max_width / col_count
        return [base for _ in headers]

    lengths = []

    for col in range(len(headers)):
        col_texts = [str(headers[col])] + [str(r[col]) for r in rows]
        max_len = max(len(t) for t in col_texts)
        lengths.append(max_len or 1)

    total_len = sum(lengths)
    widths = [(l / total_len) * max_width for l in lengths]
    widths = [max(w, min_width) for w in widths]

    total = sum(widths)
    if total > max_width:
        scale = max_width / total
        widths = [w * scale for w in widths]

    return widths


# ============================
# HTML PAGES ONLY
# ============================

@bp.route("/")
@login_required
@permission_required("items.view")
def index():
    tenant_id = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    q = Item.query.filter_by(status="active")
    if tenant_id is not None:
        q = q.filter_by(tenant_id=tenant_id)
    items = q.all()

    total_items = len(items)
    distinct_types = len({(x.type or "").strip() for x in items if (x.type or "").strip()})
    distinct_behaviors = len({(x.behavior or "").strip() for x in items if (x.behavior or "").strip()})
    units_count = 0
    try:
        from modules.items.models.item_units_model import ItemUnit
        uq = ItemUnit.query
        if tenant_id is not None and hasattr(ItemUnit, "tenant_id"):
            uq = uq.filter_by(tenant_id=tenant_id)
        units_count = uq.count()
    except Exception:
        units_count = len({getattr(x, "base_unit", "") for x in items if getattr(x, "base_unit", "")})

    item_kpis = {
        "total": total_items,
        "types": distinct_types,
        "units": units_count,
        "behaviors": distinct_behaviors,
    }
    return render_template("items/index.html", item_kpis=item_kpis)


@bp.route("/archive")
@login_required
@permission_required("items.view")
def archive_page():
    tenant_id = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    q = Item.query.filter_by(status="archived")
    if tenant_id is not None:
        q = q.filter_by(tenant_id=tenant_id)
    items = q.all()
    return render_template("items/archive.html", items=items)


@bp.route("/recycle")
@login_required
@permission_required("items.view")
def recycle_page():
    tenant_id = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    q = Item.query.filter_by(status="deleted")
    if tenant_id is not None:
        q = q.filter_by(tenant_id=tenant_id)
    items = q.all()
    return render_template("items/recycle.html", items=items)


@bp.route("/report")
@login_required
@permission_required("items.view")
def items_report_page():
    type_filter = request.args.get("type")
    behavior_filter = request.args.get("behavior")
    status_filter = request.args.get("status")

    filters = {
        "type": type_filter or None,
        "behavior": behavior_filter or None,
        "status": status_filter or None,
    }

    report = get_items_report(filters)

    return render_template(
        "items/report.html",
        report=report,
        selected_type=type_filter,
        selected_behavior=behavior_filter,
        selected_status=status_filter,
    )


# ============================
# PDF EXPORT
# ============================

@bp.route("/report/pdf")
@login_required
@permission_required("items.view")
def export_pdf():
    type_filter = request.args.get("type")
    behavior_filter = request.args.get("behavior")
    status_filter = request.args.get("status")

    filters = {
        "type": type_filter or None,
        "behavior": behavior_filter or None,
        "status": status_filter or None,
    }

    report = get_items_report(filters)

    pdf = ReportPDF(
        title="تقرير المنتجات",
        subtitle="تقرير صادر عن قسم المنتجات"
    )

    summary_rows = [
        ("عدد المنتجات", len(report)),
        ("عدد الأنواع", len({r['type'] for r in report if r['type']})),
        ("عدد السلوكيات", len({r['behavior'] for r in report if r['behavior']})),
    ]

    headers = [
        "الاسم",
        "الكود",
        "النوع",
        "السلوك",
        "الوحدة",
        "سعر البيع",
        "سعر التكلفة",
        "الحالة"
    ]

    rows = [
        [
            r["name"],
            r["code"],
            r["type"] or "-",
            r["behavior"] or "-",
            r["base_unit"] or "-",
            r["base_price"],
            r["cost_price"],
            r["status"],
        ]
        for r in report
    ]

    widths = smart_column_widths(headers, rows)

    pdf.add_page()
    pdf.add_summary(summary_rows, datetime.now())
    pdf.add_table(headers, widths, rows)

    pdf.set_compression(False)
    pdf_bytes = pdf.output(dest="S").encode("latin1", "replace")

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=items_report.pdf"}
    )


@bp.route("/report-data")
@login_required
@permission_required("items.view")
def report_data():
    type_filter = request.args.get("type")
    behavior_filter = request.args.get("behavior")
    status_filter = request.args.get("status")

    filters = {
        "type": type_filter or None,
        "behavior": behavior_filter or None,
        "status": status_filter or None,
    }

    report = get_items_report(filters)

    return {
        "ok": True,
        "report": report
    }


# ============================
# EDIT PAGE
# ============================

@bp.route("/edit/<int:item_id>", methods=["GET", "POST"])
@login_required
@permission_required("items.edit")
def edit_page(item_id):
    item = Item.query.get_or_404(item_id)

    if request.method == "POST":
        data = request.form.to_dict()
        items_service.update(item_id, data)
        return redirect(url_for("items.index"))

    return render_template("items/edit.html", item=item)


# ============================
# DETAILS MODAL
# ============================

@bp.get("/details_modal/<int:item_id>")
@login_required
@permission_required("items.view")
def item_details_modal(item_id):
    item = Item.query.get_or_404(item_id)
    return render_template("items/details_modal.html", item=item)