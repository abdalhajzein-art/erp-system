from flask import Blueprint, request, jsonify, Response
from utils.access_control import require_auth, permission_required

from extensions import db
from models.items import Item, ItemUnit, ItemAttribute
from blueprints.items.services import (
    create_item,
    update_item,
    delete_item,
    get_item_by_id,
    get_item_fullview,
    get_items_report,
    normalize_text,
    check_duplicate_item,
)

from io import BytesIO
from datetime import datetime

bp = Blueprint("items_api", __name__, url_prefix="/api/items")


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
        "status": i.status,
        "created_at": i.created_at,
        "updated_at": i.updated_at,
    }


# ============================================================
# CRUD
# ============================================================

@bp.get("")
@require_auth
@permission_required("ITEMS_VIEW")
def list_items():
    items = Item.query.filter(Item.status != "deleted").all()
    return jsonify({"ok": True, "items": [item_to_dict(i) for i in items]})


@bp.post("")
@require_auth
@permission_required("ITEMS_ADD")
def create_item_api():
    data = request.get_json() or {}
    try:
        new_id = create_item(data)
        return jsonify({"ok": True, "item_id": new_id})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.get("/<int:item_id>")
@require_auth
@permission_required("ITEMS_VIEW")
def get_item_api(item_id):
    item = Item.query.get(item_id)
    if not item:
        return jsonify({"ok": False, "error": "not_found"}), 404
    return jsonify({"ok": True, "item": item_to_dict(item)})


@bp.put("/<int:item_id>")
@require_auth
@permission_required("ITEMS_EDIT")
def update_item_api(item_id):
    data = request.get_json() or {}
    try:
        update_item(item_id, data)
        return jsonify({"ok": True, "item_id": item_id})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@bp.delete("/<int:item_id>")
@require_auth
@permission_required("ITEMS_DELETE")
def delete_item_api(item_id):
    try:
        delete_item(item_id)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ============================================================
# Archive / Restore / Recycle
# ============================================================

@bp.post("/<int:item_id>/archive")
@require_auth
@permission_required("ITEMS_DELETE")
def archive_item(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "archived"
    db.session.commit()
    return jsonify({"ok": True})


@bp.post("/<int:item_id>/restore")
@require_auth
@permission_required("ITEMS_DELETE")
def restore_item(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "active"
    db.session.commit()
    return jsonify({"ok": True})


@bp.post("/<int:item_id>/recycle")
@require_auth
@permission_required("ITEMS_DELETE")
def recycle_item(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "deleted"
    db.session.commit()
    return jsonify({"ok": True})


@bp.delete("/<int:item_id>/purge")
@require_auth
@permission_required("ITEMS_DELETE")
def purge_item(item_id):
    item = Item.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    return jsonify({"ok": True})


# ============================================================
# FullView
# ============================================================

@bp.get("/<int:item_id>/full")
@require_auth
@permission_required("ITEMS_VIEW")
def fullview(item_id):
    fv = get_item_fullview(item_id)
    return jsonify({"ok": True, "item": fv})


# ============================================================
# Units
# ============================================================

@bp.get("/<int:item_id>/units")
@require_auth
@permission_required("ITEMS_VIEW")
def list_units(item_id):
    units = ItemUnit.query.filter_by(item_id=item_id).all()
    return jsonify({"ok": True, "units": [u.to_dict() for u in units]})


@bp.post("/<int:item_id>/units")
@require_auth
@permission_required("ITEMS_EDIT")
def add_unit(item_id):
    data = request.get_json() or {}
    unit = ItemUnit(
        item_id=item_id,
        name=data.get("name"),
        factor=data.get("factor", 1),
        is_base=data.get("is_base", False),
    )
    db.session.add(unit)
    db.session.commit()
    return jsonify({"ok": True, "unit": unit.to_dict()})


@bp.delete("/units/<int:unit_id>")
@require_auth
@permission_required("ITEMS_EDIT")
def delete_unit(unit_id):
    unit = ItemUnit.query.get_or_404(unit_id)
    db.session.delete(unit)
    db.session.commit()
    return jsonify({"ok": True})


# ============================================================
# Attributes
# ============================================================

@bp.get("/<int:item_id>/attributes")
@require_auth
@permission_required("ITEMS_VIEW")
def list_attributes(item_id):
    attrs = ItemAttribute.query.filter_by(item_id=item_id).all()
    return jsonify({"ok": True, "attributes": [a.to_dict() for a in attrs]})


@bp.post("/<int:item_id>/attributes")
@require_auth
@permission_required("ITEMS_EDIT")
def add_attribute(item_id):
    data = request.get_json() or {}
    attr = ItemAttribute(
        item_id=item_id,
        key=data.get("key"),
        type=data.get("type", "text"),
        value=data.get("value"),
    )
    db.session.add(attr)
    db.session.commit()
    return jsonify({"ok": True, "attribute": attr.to_dict()})


@bp.delete("/attributes/<int:attr_id>")
@require_auth
@permission_required("ITEMS_EDIT")
def delete_attribute(attr_id):
    attr = ItemAttribute.query.get_or_404(attr_id)
    db.session.delete(attr)
    db.session.commit()
    return jsonify({"ok": True})


# ============================================================
# Search
# ============================================================

@bp.get("/search")
@require_auth
@permission_required("ITEMS_VIEW")
def search_items():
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
    return jsonify({"ok": True, "items": [item_to_dict(i) for i in items]})


@bp.get("/autocomplete")
@require_auth
@permission_required("ITEMS_VIEW")
def autocomplete():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"ok": True, "items": []})

    normalized = normalize_text(q)
    items = (
        Item.query
        .filter(Item.normalized_name.ilike(f"%{normalized}%"))
        .order_by(Item.name.asc())
        .limit(10)
        .all()
    )

    return jsonify({
        "ok": True,
        "items": [{"id": i.id, "name": i.name} for i in items]
    })


@bp.get("/normalized")
@require_auth
@permission_required("ITEMS_VIEW")
def normalized_search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"ok": True, "items": []})

    normalized = normalize_text(q)
    items = Item.query.filter(Item.normalized_name.ilike(f"%{normalized}%")).all()

    return jsonify({"ok": True, "items": [item_to_dict(i) for i in items]})


@bp.get("/quick-search")
@require_auth
@permission_required("ITEMS_VIEW")
def quick_search():
    q = request.args.get("q", "").strip()
    if not q or len(q) < 2:
        return jsonify({"ok": True, "items": []})

    normalized = normalize_text(q)
    items = (
        Item.query
        .filter(Item.normalized_name.ilike(f"%{normalized}%"))
        .order_by(Item.name.asc())
        .limit(20)
        .all()
    )

    return jsonify({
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
    })


@bp.get("/check-duplicate")
@require_auth
@permission_required("ITEMS_ADD")
def check_duplicate():
    name = request.args.get("name", "").strip()
    if not name:
        return jsonify({"ok": False, "error": "Missing name"}), 400

    matches = check_duplicate_item(name)
    return jsonify({"ok": True, "matches": matches})


# ============================================================
# KPI
# ============================================================

@bp.get("/kpi")
@require_auth
@permission_required("ITEMS_VIEW")
def items_kpi():
    items = Item.query.all()

    return jsonify({
        "ok": True,
        "total": len(items),
        "types": len({i.type for i in items if i.type}),
        "units": len({i.base_unit for i in items if i.base_unit}),
        "behaviors": len({i.behavior for i in items if i.behavior}),
    })


# ============================================================
# Reports
# ============================================================

@bp.get("/report")
@require_auth
@permission_required("ITEMS_VIEW")
def items_report():
    filters = {
        "type": request.args.get("type") or None,
        "behavior": request.args.get("behavior") or None,
        "status": request.args.get("status") or None,
    }

    report = get_items_report(filters)
    return jsonify({"ok": True, "report": report})


@bp.get("/report/pdf")
@require_auth
@permission_required("ITEMS_VIEW")
def items_report_pdf():
    from utils.pdf_engine import ReportPDF

    filters = {
        "type": request.args.get("type") or None,
        "behavior": request.args.get("behavior") or None,
        "status": request.args.get("status") or None,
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

    rows = [
        [
            r["name"],
            r["code"],
            r["sku"],
            r["type"] or "-",
            r["behavior"] or "-",
            r["base_unit"] or "-",
        ]
        for r in report
    ]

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
# Quick Create
# ============================================================

@bp.post("/quick-create")
@require_auth
@permission_required("ITEMS_ADD")
def quick_create():
    data = request.get_json() or {}

    name = data.get("name", "").strip()
    unit = data.get("unit", "").strip()
    price = float(data.get("price", 0))

    if not name:
        return jsonify({"ok": False, "error": "اسم الصنف مطلوب"}), 400

    normalized = normalize_text(name)

    existing = Item.query.filter(Item.normalized_name == normalized).first()
    if existing:
        return jsonify({
            "ok": True,
            "item_id": existing.id,
            "name": existing.name,
            "exists": True
        })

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

    return jsonify({
        "ok": True,
        "item_id": new_item.id,
        "name": new_item.name,
        "exists": False
    })


# ============================================================
# Compatibility
# ============================================================

@bp.get("/details/<int:item_id>")
@require_auth
@permission_required("ITEMS_VIEW")
def compat_details(item_id):
    return jsonify({"ok": True, "item": get_item_fullview(item_id)})


@bp.get("/stats/<int:item_id>")
@require_auth
@permission_required("ITEMS_VIEW")
def compat_stats(item_id):
    return jsonify({"ok": True, "stats": get_item_fullview(item_id)["stats"]})


@bp.get("/last-orders/<int:item_id>")
@require_auth
@permission_required("ITEMS_VIEW")
def compat_last_orders(item_id):
    return jsonify({"ok": True, "orders": get_item_fullview(item_id)["relations"]["last_orders"]})


@bp.get("/suppliers/<int:item_id>")
@require_auth
@permission_required("ITEMS_VIEW")
def compat_suppliers(item_id):
    return jsonify({"ok": True, "suppliers": get_item_fullview(item_id)["relations"]["suppliers"]})


@bp.get("/warehouses/<int:item_id>")
@require_auth
@permission_required("ITEMS_VIEW")
def compat_warehouses(item_id):
    return jsonify({"ok": True, "warehouses": get_item_fullview(item_id)["relations"]["warehouses"]})