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
    sector_ctx = None
    try:
        from extensions import db
        from modules.tenants.models.tenant_model import Tenant
        from core.dna.sector_profile import get_tenant_sector_context
        t_obj = db.session.get(Tenant, int(tenant_id)) if tenant_id is not None else Tenant.get_current()
        sector_ctx = get_tenant_sector_context(t_obj)
    except Exception:
        sector_ctx = None

    return render_template("items/index.html", item_kpis=item_kpis, sector_ctx=sector_ctx)


@bp.route("/api/sector-profile")
@login_required
@permission_required("items.view")
def api_items_sector_profile():
    from flask import jsonify
    from extensions import db
    from modules.tenants.models.tenant_model import Tenant
    from core.dna.sector_profile import get_tenant_sector_context

    tenant_id = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    t_obj = db.session.get(Tenant, int(tenant_id)) if tenant_id is not None else Tenant.get_current()
    return jsonify({"ok": True, "sector": get_tenant_sector_context(t_obj)})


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


# ============================================================
# TENANT CUSTOM FIELDS & LABELS (ZERO-MIGRATION CUSTOMIZATION)
# ============================================================

def _get_active_tenant():
    from extensions import db
    from modules.tenants.models.tenant_model import Tenant
    tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
    if tid is not None:
        t = db.session.get(Tenant, int(tid))
        if t:
            return t
    return Tenant.get_current()


def _slug_field_key(raw: str) -> str:
    import re
    s = re.sub(r"[^a-zA-Z0-9_]+", "_", (raw or "").strip().lower()).strip("_")
    return s[:48]


@bp.route("/api/custom-fields", methods=["GET"])
@login_required
@permission_required("items.view")
def api_get_custom_fields():
    from flask import jsonify
    from core.dna.sector_profile import get_tenant_sector_context, get_sector_profile

    tenant = _get_active_tenant()
    ctx = get_tenant_sector_context(tenant)
    settings = (tenant.get_settings() if tenant else {}) or {}
    cf = settings.get("custom_fields") if isinstance(settings.get("custom_fields"), dict) else {}
    fields = cf.get("items") if isinstance(cf.get("items"), list) else []

    profile = get_sector_profile(ctx["code"])
    raw_suggestions = profile.get("fields") if isinstance(profile.get("fields"), list) else []
    suggestions = []
    for f in raw_suggestions[:12]:
        if isinstance(f, dict) and f.get("name"):
            raw_opts = f.get("options") if isinstance(f.get("options"), list) else []
            opts = [
                (o.get("label_ar") or o.get("label") or o.get("value")) if isinstance(o, dict) else str(o)
                for o in raw_opts
            ]
            suggestions.append({
                "key": _slug_field_key(f["name"]),
                "label_ar": f.get("label_ar") or f.get("label") or f["name"],
                "type": f.get("type") if f.get("type") in ("text", "number", "date", "select") else "text",
                "options": [str(x) for x in opts if x],
            })

    return jsonify({
        "ok": True,
        "sector": ctx,
        "fields": fields,
        "suggestions": suggestions,
        "labels": ctx["labels"],
    })


@bp.route("/api/custom-fields", methods=["POST"])
@login_required
@permission_required("items.edit")
def api_save_custom_field():
    from flask import jsonify
    import hashlib
    tenant = _get_active_tenant()
    if not tenant:
        return jsonify({"ok": False, "error": "المستأجر غير محدد"}), 400

    data = request.get_json() or {}
    label_ar = str(data.get("label_ar") or "").strip()
    if not label_ar:
        return jsonify({"ok": False, "error": "اسم الحقل مطلوب"}), 400

    ftype = str(data.get("type") or "text").strip().lower()
    if ftype not in ("text", "number", "date", "select"):
        ftype = "text"

    key = _slug_field_key(data.get("key") or "")
    if not key:
        h = hashlib.md5(label_ar.encode("utf-8")).hexdigest()[:6]
        key = f"cf_{h}"

    raw_opts = data.get("options") if isinstance(data.get("options"), list) else []
    options = [str(x).strip() for x in raw_opts if str(x).strip()][:30]

    settings = dict(tenant.get_settings() or {})
    cf = dict(settings.get("custom_fields") or {})
    items_fields = list(cf.get("items") or [])

    entry = {"key": key, "label_ar": label_ar, "type": ftype, "options": options}
    replaced = False
    for idx, existing in enumerate(items_fields):
        if isinstance(existing, dict) and existing.get("key") == key:
            items_fields[idx] = entry
            replaced = True
            break
    if not replaced:
        items_fields.append(entry)

    cf["items"] = items_fields
    tenant.update_settings(custom_fields=cf)
    return jsonify({"ok": True, "field": entry, "fields": items_fields})


@bp.route("/api/custom-fields/<string:field_key>", methods=["DELETE"])
@login_required
@permission_required("items.edit")
def api_delete_custom_field(field_key):
    from flask import jsonify
    tenant = _get_active_tenant()
    if not tenant:
        return jsonify({"ok": False, "error": "المستأجر غير محدد"}), 400

    settings = dict(tenant.get_settings() or {})
    cf = dict(settings.get("custom_fields") or {})
    items_fields = [f for f in (cf.get("items") or []) if isinstance(f, dict) and f.get("key") != field_key]
    cf["items"] = items_fields
    tenant.update_settings(custom_fields=cf)
    return jsonify({"ok": True, "fields": items_fields})


@bp.route("/api/custom-labels", methods=["POST"])
@login_required
@permission_required("items.edit")
def api_save_custom_labels():
    from flask import jsonify
    tenant = _get_active_tenant()
    if not tenant:
        return jsonify({"ok": False, "error": "المستأجر غير محدد"}), 400

    data = request.get_json() or {}
    allowed = ("items_title", "items_subtitle", "customers_label", "orders_label")
    settings = dict(tenant.get_settings() or {})
    cl = dict(settings.get("custom_labels") or {})
    for k in allowed:
        if k in data:
            val = str(data.get(k) or "").strip()
            if val:
                cl[k] = val[:160]
            else:
                cl.pop(k, None)

    tenant.update_settings(custom_labels=cl)
    return jsonify({"ok": True, "labels": cl})


@bp.route("/api/<int:item_id>/custom-values", methods=["GET", "POST"])
@login_required
@permission_required("items.view")
def api_item_custom_values(item_id):
    from flask import jsonify
    from extensions import db
    from modules.items.models.items_model import ItemAttribute

    tenant = _get_active_tenant()
    if not tenant:
        return jsonify({"ok": False, "error": "tenant_not_set"}), 400

    item = Item.query.filter_by(id=item_id, tenant_id=tenant.id).first()
    if not item:
        return jsonify({"ok": False, "error": "not_found"}), 404

    if request.method == "POST":
        data = request.get_json() or {}
        values = data.get("values") if isinstance(data.get("values"), dict) else {}
        for k, v in values.items():
            key = _slug_field_key(str(k))
            if not key:
                continue
            attr = ItemAttribute.query.filter_by(item_id=item.id, key=key, tenant_id=tenant.id).first()
            if attr:
                attr.value = str(v if v is not None else "")[:255]
            else:
                db.session.add(ItemAttribute(item_id=item.id, key=key, type="custom", value=str(v if v is not None else "")[:255], tenant_id=tenant.id))
        db.session.commit()

    attrs = ItemAttribute.query.filter_by(item_id=item.id, tenant_id=tenant.id).all()
    return jsonify({"ok": True, "values": {a.key: a.value for a in attrs}})
