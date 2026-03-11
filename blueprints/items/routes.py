from flask import Blueprint, request, jsonify, render_template, redirect, url_for
from sqlalchemy import or_

from utils.auth_middleware import login_required
from utils.access_control import permission_required

from extensions import db
from models.items import Item, ItemUnit, ItemAttribute

from .services import (
    create_item,
    update_item,
    get_item_by_id,
    delete_item,
    get_items_report,
    normalize_text,
    check_duplicate_item,
    find_similar_items,
    get_item_fullview,
)

bp = Blueprint("items", __name__, url_prefix="/items")

# ============================================================
# Pages
# ============================================================

@bp.route("/")
@login_required
@permission_required("ITEMS_VIEW")
def index():
    return render_template("items/index.html")


@bp.route("/archive")
@login_required
@permission_required("ITEMS_VIEW")
def archive_page():
    items = Item.query.filter_by(status="archived").all()
    return render_template("items/archive.html", items=items)


@bp.route("/recycle")
@login_required
@permission_required("ITEMS_VIEW")
def recycle_page():
    items = Item.query.filter_by(status="deleted").all()
    return render_template("items/recycle.html", items=items)


# ============================================================
# ARCHIVE ACTIONS
# ============================================================

@bp.post("/archive/<int:item_id>")
@login_required
@permission_required("ITEMS_DELETE")
def archive_item(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "archived"
    db.session.commit()
    return jsonify({"success": True})


@bp.post("/archive/restore/<int:item_id>")
@login_required
@permission_required("ITEMS_DELETE")
def restore_from_archive(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "active"
    db.session.commit()
    return jsonify({"success": True})


@bp.post("/archive/move_to_recycle/<int:item_id>")
@login_required
@permission_required("ITEMS_DELETE")
def archive_move_to_recycle(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "deleted"
    db.session.commit()
    return jsonify({"success": True})


@bp.post("/archive/move_all_to_recycle")
@login_required
@permission_required("ITEMS_DELETE")
def archive_move_all_to_recycle():
    items = Item.query.filter_by(status="archived").all()
    for item in items:
        item.status = "deleted"
    db.session.commit()
    return jsonify({"success": True})


# ============================================================
# RECYCLE BIN ACTIONS
# ============================================================

@bp.post("/recycle/restore/<int:item_id>")
@login_required
@permission_required("ITEMS_DELETE")
def restore_from_recycle(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "active"
    db.session.commit()
    return jsonify({"success": True})


@bp.post("/recycle/purge/<int:item_id>")
@login_required
@permission_required("ITEMS_DELETE")
def purge_item(item_id):
    item = Item.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    return jsonify({"success": True})


@bp.post("/recycle/purge_all")
@login_required
@permission_required("ITEMS_DELETE")
def purge_all_recycle():
    items = Item.query.filter_by(status="deleted").all()
    for item in items:
        db.session.delete(item)
    db.session.commit()
    return jsonify({"success": True})

# ============================================================
# Helper
# ============================================================

def item_to_dict(i):
    return {
        "id": i.id,
        "name": i.name,
        "normalized_name": i.normalized_name,
        "code": i.code,
        "sku": i.sku,
        "type": i.type,
        "behavior": i.behavior,
        "base_unit": i.base_unit,

        "has_weight": i.has_weight,
        "has_volume": i.has_volume,
        "is_composite": i.is_composite,
        "is_expirable": i.is_expirable,
        "is_batch_tracked": i.is_batch_tracked,
        "is_serial_tracked": i.is_serial_tracked,

        "base_price": i.base_price,
        "cost_price": i.cost_price,

        "units_json": getattr(i, "units_json", None),
        "attributes_json": getattr(i, "attributes_json", None),

        "status": i.status,
        "tenant_id": i.tenant_id,
        "created_at": i.created_at,
        "updated_at": i.updated_at,
    }


# ============================================================
# CRUD — Create / Update / Get / Delete
# ============================================================

@bp.post("/api/create")
@bp.post("/api/add")
@login_required
@permission_required("ITEMS_ADD")
def api_create_item():
    data = request.get_json() or {}
    try:
        new_id = create_item(data)
        return {"status": "success", "item": new_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}, 400


@bp.put("/api/update/<int:item_id>")
@login_required
@permission_required("ITEMS_EDIT")
def api_update_item(item_id):
    data = request.get_json() or {}
    try:
        update_item(item_id, data)
        return {"status": "success", "item": item_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}, 400


@bp.get("/api/get/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_get_item(item_id):
    item = Item.query.get(item_id)
    if not item:
        return {"status": "error", "error": "Item not found"}, 404

    units = ItemUnit.query.filter_by(item_id=item_id).all()
    attrs = ItemAttribute.query.filter_by(item_id=item_id).all()

    item_dict = item_to_dict(item)
    item_dict["units"] = [u.to_dict() for u in units]
    item_dict["attributes"] = [a.to_dict() for a in attrs]

    return {"status": "success", "item": item_dict}


@bp.delete("/api/delete/<int:item_id>")
@login_required
@permission_required("ITEMS_DELETE")
def api_delete_item(item_id):
    try:
        delete_item(item_id)
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "error": str(e)}, 400



@bp.post("/api/update-full/<int:item_id>")
@login_required
@permission_required("ITEMS_EDIT")
def api_update_full_item(item_id):
    data = request.get_json() or {}

    item = Item.query.get_or_404(item_id)

    try:
        # ============================================================
        # 1) تحديث البيانات الأساسية
        # ============================================================
        item.name = data.get("name", item.name)
        item.normalized_name = normalize_text(item.name)
        item.code = data.get("code", item.code)
        item.sku = data.get("sku", item.sku)
        item.type = data.get("type", item.type)
        item.behavior = data.get("behavior", item.behavior)
        item.base_unit = data.get("base_unit", item.base_unit)

        # ============================================================
        # 2) تحديث الأسعار
        # ============================================================
        item.base_price = data.get("base_price", item.base_price)
        item.cost_price = data.get("cost_price", item.cost_price)

        # ============================================================
        # 3) تحديث الفلاجز
        # ============================================================
        flags = data.get("flags", {})
        item.has_weight = flags.get("has_weight", item.has_weight)
        item.has_volume = flags.get("has_volume", item.has_volume)
        item.is_composite = flags.get("is_composite", item.is_composite)
        item.is_expirable = flags.get("is_expirable", item.is_expirable)
        item.is_batch_tracked = flags.get("is_batch_tracked", item.is_batch_tracked)
        item.is_serial_tracked = flags.get("is_serial_tracked", item.is_serial_tracked)

        # ============================================================
        # 4) تحديث الوحدات
        # ============================================================
        units = data.get("units", [])
        for u in units:
            if u.get("id"):  
                # تعديل وحدة موجودة
                unit = ItemUnit.query.get(u["id"])
                if unit:
                    unit.name = u.get("name", unit.name)
                    unit.factor = u.get("factor", unit.factor)
                    unit.is_base = u.get("is_base", unit.is_base)
            else:
                # إضافة وحدة جديدة
                new_unit = ItemUnit(
                    item_id=item_id,
                    name=u.get("name"),
                    factor=u.get("factor", 1),
                    is_base=u.get("is_base", False)
                )
                db.session.add(new_unit)

        # ============================================================
        # 5) تحديث الخصائص
        # ============================================================
        attrs = data.get("attributes", [])
        for a in attrs:
            if a.get("id"):
                # تعديل خاصية موجودة
                attr = ItemAttribute.query.get(a["id"])
                if attr:
                    attr.key = a.get("key", attr.key)
                    attr.type = a.get("type", attr.type)
                    attr.value = a.get("value", attr.value)
            else:
                # إضافة خاصية جديدة
                new_attr = ItemAttribute(
                    item_id=item_id,
                    key=a.get("key"),
                    type=a.get("type", "text"),
                    value=a.get("value")
                )
                db.session.add(new_attr)

        # ============================================================
        # 6) حفظ التعديلات
        # ============================================================
        db.session.commit()

        return {"ok": True, "item_id": item_id}

    except Exception as e:
        db.session.rollback()
        return {"ok": False, "error": str(e)}, 400
        
        
# ============================================================
# 🔥 FullView موحّد
# ============================================================

@bp.get("/api/full/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_item_fullview(item_id):
    fv = get_item_fullview(item_id)
    return {"ok": True, "item": fv}


# ============================================================
# 🔹 FullView APIs منفصلة (للتوافق مع الواجهة الحالية)
# ============================================================

@bp.get("/api/details/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_item_details(item_id):
    return {"ok": True, "item": get_item_fullview(item_id)}


@bp.get("/api/stats/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_item_stats(item_id):
    return {"ok": True, "stats": get_item_fullview(item_id)["stats"]}


@bp.get("/api/last-orders/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_item_last_orders(item_id):
    return {"ok": True, "orders": get_item_fullview(item_id)["relations"]["last_orders"]}


@bp.get("/api/suppliers/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_item_suppliers(item_id):
    return {"ok": True, "suppliers": get_item_fullview(item_id)["relations"]["suppliers"]}


@bp.get("/api/warehouses/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_item_warehouses(item_id):
    return {"ok": True, "warehouses": get_item_fullview(item_id)["relations"]["warehouses"]}


@bp.get("/api/prices/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_item_prices(item_id):
    return {"ok": True, "prices": get_item_fullview(item_id)["relations"]["prices"]}


# ============================================================
# Duplicate Check
# ============================================================

@bp.get("/api/check_duplicate")
@login_required
@permission_required("ITEMS_ADD")
def api_check_duplicate():
    name = request.args.get("name", "").strip()
    if not name:
        return {"status": "error", "error": "Missing name"}, 400

    matches = check_duplicate_item(name)
    return {"status": "success", "matches": matches}


# ============================================================
# Autocomplete / Normalized Search
# ============================================================

@bp.get("/api/autocomplete")
@login_required
@permission_required("ITEMS_VIEW")
def api_autocomplete():
    q = request.args.get("q", "").strip()
    if not q:
        return {"status": "success", "items": []}

    normalized = normalize_text(q)

    items = (
        Item.query
        .filter(Item.normalized_name.ilike(f"%{normalized}%"))
        .order_by(Item.name.asc())
        .limit(10)
        .all()
    )

    return {
        "status": "success",
        "items": [{"id": i.id, "name": i.name} for i in items]
    }


@bp.get("/api/normalized_search")
@login_required
@permission_required("ITEMS_VIEW")
def api_normalized_search():
    q = request.args.get("q", "").strip()
    if not q:
        return {"status": "success", "items": []}

    normalized = normalize_text(q)

    items = Item.query.filter(
        Item.normalized_name.ilike(f"%{normalized}%")
    ).all()

    return {"status": "success", "items": [item_to_dict(i) for i in items]}


# ============================================================
# KPI
# ============================================================

@bp.get("/api/kpi/items")
@login_required
@permission_required("ITEMS_VIEW")
def api_items_kpi():
    items = Item.query.all()

    total = len(items)
    types = len({i.type for i in items if i.type})
    units = len({i.base_unit for i in items if i.base_unit})
    behaviors = len({i.behavior for i in items if i.behavior})

    return {
        "status": "success",
        "total": total,
        "types": types,
        "units": units,
        "behaviors": behaviors,
    }


# ============================================================
# Search / List
# ============================================================

@bp.get("/api/search")
@login_required
@permission_required("ITEMS_VIEW")
def api_search_items():
    q = request.args.get("q", "").strip()
    type_filter = request.args.get("type")
    behavior_filter = request.args.get("behavior")

    query = Item.query

    if q:
        normalized = normalize_text(q)
        query = query.filter(Item.normalized_name.ilike(f"%{normalized}%"))

    if type_filter and type_filter != "any":
        query = query.filter(Item.type == type_filter)

    if behavior_filter and behavior_filter != "any":
        query = query.filter(Item.behavior == behavior_filter)

    items = query.all()
    return {"status": "success", "items": [item_to_dict(i) for i in items]}


@bp.get("/api/search_all")
@login_required
@permission_required("ITEMS_VIEW")
def api_search_all():
    items = Item.query.all()
    return {"status": "success", "items": [item_to_dict(i) for i in items]}


@bp.get("/api/list")
@login_required
@permission_required("ITEMS_VIEW")
def api_list_items():
    items = Item.query.all()
    return {"status": "success", "items": [item_to_dict(i) for i in items]}


# ============================================================
# تقرير المنتجات — صفحة
# ============================================================

@bp.route("/report")
@login_required
@permission_required("ITEMS_VIEW")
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


# ============================================================
# تقرير المنتجات — API
# ============================================================

@bp.route("/report-data")
@login_required
@permission_required("ITEMS_VIEW")
def items_report_data():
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


# ============================================================
# PDF Export
# ============================================================

@bp.route("/report/pdf")
@login_required
@permission_required("ITEMS_VIEW")
def export_pdf():
    print(">>> EXPORTING ITEMS PDF USING NEW FPDF ENGINE")

    from utils.pdf_engine import ReportPDF
    from datetime import datetime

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

    headers = ["الاسم", "الكود", "SKU", "النوع", "السلوك", "الوحدة"]
    widths = [45, 25, 25, 25, 25, 25]

    rows = []
    for r in report:
        rows.append([
            r["name"],
            r["code"],
            r["sku"],
            r["type"] or "-",
            r["behavior"] or "-",
            r["base_unit"] or "-",
        ])

    pdf.add_page()
    pdf.add_summary(summary_rows, datetime.now())
    pdf.add_table(headers, widths, rows)

    pdf_bytes = bytes(pdf.output(dest="S"))

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=items_report.pdf"}
    )


# ============================================================
# صفحة تعديل المنتج / الأرشفة
# ============================================================

@bp.route("/edit/<int:item_id>", methods=["GET", "POST"])
@login_required
@permission_required("ITEMS_EDIT")
def edit_page(item_id):
    item = Item.query.get_or_404(item_id)

    if request.method == "POST":
        data = request.form.to_dict()
        update_item(item_id, data)
        return redirect(url_for("items.index"))

    return render_template("items/edit.html", item=item)


# ============================================================
# UNITS API
# ============================================================

@bp.get("/api/unit/list/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_list_units(item_id):
    units = ItemUnit.query.filter_by(item_id=item_id).all()
    return {
        "status": "success",
        "units": [u.to_dict() for u in units]
    }


@bp.post("/api/unit/add/<int:item_id>")
@login_required
@permission_required("ITEMS_EDIT")
def api_add_unit(item_id):
    data = request.get_json() or {}

    unit = ItemUnit(
        item_id=item_id,
        name=data.get("name"),
        factor=data.get("factor"),
        is_base=data.get("is_base", False),
    )

    db.session.add(unit)
    db.session.commit()

    return {
        "status": "success",
        "unit": unit.to_dict()
    }


@bp.delete("/api/unit/delete/<int:unit_id>")
@login_required
@permission_required("ITEMS_EDIT")
def api_delete_unit(unit_id):
    unit = ItemUnit.query.get_or_404(unit_id)
    db.session.delete(unit)
    db.session.commit()
    return {"status": "success"}


# ============================================================
# ATTRIBUTES API
# ============================================================

@bp.get("/api/attribute/list/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def api_list_attributes(item_id):
    attrs = ItemAttribute.query.filter_by(item_id=item_id).all()
    return {
        "status": "success",
        "attributes": [a.to_dict() for a in attrs]
    }


@bp.post("/api/attribute/add/<int:item_id>")
@login_required
@permission_required("ITEMS_EDIT")
def api_add_attribute(item_id):
    data = request.get_json() or {}

    attr = ItemAttribute(
        item_id=item_id,
        key=data.get("key"),
        type=data.get("type", "text"),
        value=data.get("value"),
    )

    db.session.add(attr)
    db.session.commit()

    return {
        "status": "success",
        "attribute": attr.to_dict()
    }


@bp.delete("/api/attribute/delete/<int:attr_id>")
@login_required
@permission_required("ITEMS_EDIT")
def api_delete_attribute(attr_id):
    attr = ItemAttribute.query.get_or_404(attr_id)
    db.session.delete(attr)
    db.session.commit()
    return {"status": "success"}


# ============================================================
# Quick Search for PO Modal
# ============================================================

@bp.get("/api/quick-search")
@login_required
@permission_required("ITEMS_VIEW")
def api_quick_search():
    q = request.args.get("q", "").strip()
    if not q or len(q) < 2:
        return {"ok": True, "items": []}

    normalized = normalize_text(q)

    items = (
        Item.query
        .filter(Item.normalized_name.ilike(f"%{normalized}%"))
        .order_by(Item.name.asc())
        .limit(20)
        .all()
    )

    return {
        "ok": True,
        "items": [
            {
                "id": i.id,
                "name": i.name or i.code or i.sku or "صنف بدون اسم",
                "code": i.code,
                "sku": i.sku,
                "unit": i.base_unit,
                "price": float(i.base_price or 0),
                "type": i.type,
                "behavior": i.behavior,
            }
            for i in items
        ]
    }


# ============================================================
# Quick Create Item (PO Modal)
# ============================================================

@bp.post("/api/quick-create")
@login_required
@permission_required("ITEMS_ADD")
def api_quick_create():
    data = request.get_json() or {}

    name = data.get("name", "").strip()
    unit = data.get("unit", "").strip()
    price = float(data.get("price", 0))
    desc = data.get("description", "").strip()

    if not name:
        return {"ok": False, "error": "اسم الصنف مطلوب"}, 400

    normalized = normalize_text(name)

    existing = Item.query.filter(Item.normalized_name == normalized).first()
    if existing:
        return {
            "ok": True,
            "item_id": existing.id,
            "name": existing.name,
            "exists": True
        }

    new_item = Item(
        name=name,
        normalized_name=normalized,
        base_unit=unit or None,
        base_price=price or 0,
        cost_price=price or 0,
        status="active"
    )

    db.session.add(new_item)
    db.session.commit()

    return {
        "ok": True,
        "item_id": new_item.id,
        "name": new_item.name,
        "exists": False
    }

# ============================================================
# Full Profile Page — HTML View (Used inside modal)
# ============================================================

# ============================================================
# Full Details Modal — HTML View (Used inside FullView modal)
# ============================================================

@bp.get("/details_modal/<int:item_id>")
@login_required
@permission_required("ITEMS_VIEW")
def item_details_modal(item_id):
    item = Item.query.get_or_404(item_id)
    return render_template("items/details_modal.html", item=item)