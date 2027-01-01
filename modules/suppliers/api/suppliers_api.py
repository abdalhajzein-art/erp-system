from flask import Blueprint, request, jsonify, send_file
from flask_login import login_required
from rbac.middleware.access_control import permission_required
from extensions import db
import os
from werkzeug.utils import secure_filename

from modules.suppliers.services.suppliers_service import (
    list_suppliers,
    get_supplier,
    create_supplier,
    update_supplier,
    delete_supplier,
    get_suppliers_report,
    get_supplier_overview,
    get_supplier_stats,
    get_supplier_last_orders,
    get_supplier_top_items,
    get_supplier_warehouses,
    get_supplier_fullview,
)

from modules.suppliers.models.suppliers_model import Supplier
from modules.suppliers.models.supplier_timeline_model import SupplierTimeline
from modules.files.models.files_model import File

bp = Blueprint("suppliers_api", __name__, url_prefix="/suppliers/api")

UPLOAD_ROOT = "uploads"

# ============================================================
# LIST — WITH STATIC + DYNAMIC FILTERS (FINAL VERSION)
# ============================================================

@bp.get("/list")
@login_required
@permission_required("suppliers.view")
def api_list():
    filters = {}

    # -----------------------------
    # 1) البحث النصي
    # -----------------------------
    q = request.args.get("q", "").strip()
    if q:
        filters["q"] = q

    # -----------------------------
    # 2) الفلاتر الثابتة
    # -----------------------------
    for key in ["types", "status", "tags", "grade", "date_from", "date_to"]:
        val = request.args.get(key, "").strip()
        if val:
            filters[key] = val

    # -----------------------------
    # 3) الفلاتر الديناميكية dyn_
    # -----------------------------
    for key, value in request.args.items():
        if key.startswith("dyn_") and value.strip():
            filters[key] = value.strip()

    # -----------------------------
    # 4) استدعاء الخدمة
    # -----------------------------
    items = list_suppliers(filters=filters)

    return {"ok": True, "items": items}

# ============================================================
# UI PROFILE (DYNAMIC) — SUPPLIERS (FINAL VERSION)
# ============================================================
@bp.get("/ui-profile")
@permission_required("suppliers.view")
def api_supplier_ui_profile():
    from core.dna.context import get_sector_context
    from core.knowledge_engine.loader import load_sector_kg
    from modules.tenants.models.tenant_model import Tenant

    tenant = Tenant.get_current()
    if not tenant:
        return jsonify({
            "ok": True,
            "sector": None,
            "supplier_ui_profile": {"order": [], "groups": {}},
            "fields": []
        })

    # القطاع من المصدر الموحّد SectorContext (dna_json → settings_json → الأعمدة)
    ctx = get_sector_context(tenant)
    sector = ctx.code if ctx.is_resolved else None

    if not sector:
        return jsonify({
            "ok": True,
            "sector": None,
            "supplier_ui_profile": {"order": [], "groups": {}},
            "fields": []
        })

    # 1) حمّل KG الموردين مباشرة
    kg = load_sector_kg(sector, mode="supplier") or {}

    # 2) ui_profile الحقيقي
    ui = kg.get("ui", {})

    # 3) الحقول الحقيقية
    fields = kg.get("fields", [])

    # 4) refs من الـ KG
    refs = {
        "sub_sectors": kg.get("sub_sectors", []),
        "service_categories": kg.get("service_categories", []),
        "transport_modes": kg.get("transport_modes", []),
        "vehicle_types": kg.get("vehicle_types", [])
    }

    # 5) حلّ options_ref في الحقول العادية
    for f in fields:
        if "group" not in f:
            f["group"] = "general"

        ref = f.get("options_ref")
        if ref and ref in refs:
            f["options"] = refs[ref]

        # حلّ options_ref داخل أعمدة الجدول
        if f.get("type") == "table":
            for col in f.get("columns", []):
                col_ref = col.get("options_ref")
                if col_ref and col_ref in refs:
                    col["options"] = refs[col_ref]

    return jsonify({
        "ok": True,
        "sector": sector,
        "supplier_ui_profile": ui,
        "fields": fields
    })
    
# ============================================================
# DETAILS
# ============================================================

@bp.get("/details/<int:supplier_id>")
@login_required
@permission_required("suppliers.view")
def api_details(supplier_id):
    s = get_supplier(supplier_id)
    return {
        "ok": True,
        "supplier": {
            **s.to_dict(),
            "dynamic": s.dynamic_fields or {}
        }
    }


# ============================================================
# CREATE
# ============================================================

@bp.post("/add")
@login_required
@permission_required("suppliers.add")
def api_create():
    data = request.get_json() or {}
    supplier = create_supplier(data)
    return {"ok": True, "supplier": supplier.to_dict()}


# ============================================================
# UPDATE
# ============================================================

@bp.put("/update/<int:supplier_id>")
@login_required
@permission_required("suppliers.edit")
def api_update(supplier_id):
    data = request.get_json() or {}
    update_supplier(supplier_id, data)
    s = get_supplier(supplier_id)
    return {"ok": True, "supplier": s.to_dict()}

# ============================================================
# ARCHIVE (DELETE SUPPLIER)
# ============================================================

@bp.delete("/delete/<int:supplier_id>")
@login_required
@permission_required("suppliers.delete")
def api_archive_supplier(supplier_id):
    delete_supplier(supplier_id)   # ← هذه الدالة تعمل أرشفة وليس حذف فعلي
    return {"ok": True}
    
# ============================================================
# RESTORE
# ============================================================

@bp.post("/restore/<int:supplier_id>")
@login_required
@permission_required("suppliers.delete")
def api_restore_supplier(supplier_id):
    from modules.suppliers.services.suppliers_service import restore_supplier
    restore_supplier(supplier_id)
    return {"ok": True}


# ============================================================
# ARCHIVED LIST
# ============================================================

@bp.get("/archived")
@login_required
@permission_required("suppliers.view")
def api_archived_suppliers():
    items = Supplier.query.filter_by(is_archived=True).all()
    return {"ok": True, "items": [s.to_dict() for s in items]}


# ============================================================
# SEARCH
# ============================================================

@bp.get("/search")
@login_required
@permission_required("suppliers.view")
def api_search():
    q = request.args.get("q", "").strip()
    base = Supplier.query.filter_by(is_archived=False)

    if q:
        like = f"%{q}%"
        base = base.filter(
            (Supplier.name.ilike(like)) |
            (Supplier.company_name.ilike(like)) |
            (Supplier.phone.ilike(like))
        )

    items = base.order_by(Supplier.name).limit(20).all()
    return {"ok": True, "items": [s.to_dict() for s in items]}


# ============================================================
# TIMELINE
# ============================================================

@bp.get("/<int:supplier_id>/timeline")
@login_required
@permission_required("suppliers.view")
def api_timeline(supplier_id):
    items = SupplierTimeline.query.filter_by(
        supplier_id=supplier_id
    ).order_by(SupplierTimeline.created_at.desc()).all()

    return {"ok": True, "items": [t.to_dict() for t in items]}


@bp.post("/<int:supplier_id>/timeline")
@login_required
@permission_required("suppliers.edit")
def api_add_timeline(supplier_id):
    data = request.get_json() or {}
    item = SupplierTimeline(
        supplier_id=supplier_id,
        title=data.get("title"),
        text=data.get("text"),
    )
    db.session.add(item)
    db.session.commit()
    return {"ok": True, "item": item.to_dict()}


@bp.put("/<int:supplier_id>/timeline/<int:note_id>")
@login_required
@permission_required("suppliers.edit")
def api_update_timeline(supplier_id, note_id):
    data = request.get_json() or {}
    item = SupplierTimeline.query.filter_by(
        id=note_id, supplier_id=supplier_id
    ).first_or_404()

    item.text = data.get("text")
    db.session.commit()
    return {"ok": True, "item": item.to_dict()}


@bp.delete("/<int:supplier_id>/timeline/<int:note_id>")
@login_required
@permission_required("suppliers.edit")
def api_delete_timeline(supplier_id, note_id):
    item = SupplierTimeline.query.filter_by(
        id=note_id, supplier_id=supplier_id
    ).first_or_404()

    db.session.delete(item)
    db.session.commit()
    return {"ok": True}

# ============================================================
# SUPPLIER REPORT DATA (FULL DYNAMIC REPORT)
# ============================================================

@bp.get("/<int:supplier_id>/report-data")
@login_required
@permission_required("suppliers.view")
def supplier_report_data(supplier_id):
    from modules.suppliers.services.suppliers_service import get_supplier_report_data
    return get_supplier_report_data(supplier_id)