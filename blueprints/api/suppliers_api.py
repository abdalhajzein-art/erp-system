from flask import Blueprint, request, jsonify
from utils.access_control import require_auth
from utils.access_control import permission_required

from blueprints.suppliers.services import (
    list_suppliers,
    get_supplier,
    create_supplier,
    update_supplier,
    delete_supplier,
    get_suppliers_report,
    get_supplier_last_orders,
    get_supplier_top_items,
    get_supplier_warehouses,
    get_supplier_stats,
)

bp = Blueprint("suppliers_api", __name__, url_prefix="/api/suppliers")


# ============================================================
# Helper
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
# 1) LIST
# ============================================================
@bp.get("")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_list():
    items = [supplier_to_dict(s) for s in list_suppliers()]
    return {"ok": True, "items": items}


# ============================================================
# 2) DETAILS
# ============================================================
@bp.get("/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_details(supplier_id):
    supplier = supplier_to_dict(get_supplier(supplier_id))
    return {"ok": True, "supplier": supplier}


# ============================================================
# 3) STATS
# ============================================================
@bp.get("/stats/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_stats(supplier_id):
    return {"ok": True, "stats": get_supplier_stats(supplier_id)}


# ============================================================
# 4) LAST ORDERS
# ============================================================
@bp.get("/last-orders/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_last_orders(supplier_id):
    return {"ok": True, "orders": get_supplier_last_orders(supplier_id)}


# ============================================================
# 5) TOP ITEMS
# ============================================================
@bp.get("/top-items/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_top_items(supplier_id):
    return {"ok": True, "items": get_supplier_top_items(supplier_id)}


# ============================================================
# 6) WAREHOUSES
# ============================================================
@bp.get("/warehouses/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_warehouses(supplier_id):
    return {"ok": True, "warehouses": get_supplier_warehouses(supplier_id)}


# ============================================================
# 7) CREATE
# ============================================================
@bp.post("")
@require_auth
@permission_required("SUPPLIERS_ADD")
def api_create():
    data = request.get_json() or {}
    try:
        supplier_id = create_supplier(data)
        return {"ok": True, "supplier": supplier_id}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
# 8) UPDATE
# ============================================================
@bp.put("/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_EDIT")
def api_update(supplier_id):
    data = request.get_json() or {}
    try:
        update_supplier(supplier_id, data)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
# 9) DELETE
# ============================================================
@bp.delete("/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_DELETE")
def api_delete(supplier_id):
    try:
        delete_supplier(supplier_id)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
# 10) REPORT (JSON)
# ============================================================
@bp.get("/report")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_report():
    filters = {
        "name": request.args.get("name"),
        "company": request.args.get("company"),
        "phone": request.args.get("phone"),
    }
    report = get_suppliers_report(filters)
    return {"ok": True, "report": report}


# ============================================================
# 11) SEARCH
# ============================================================
@bp.get("/search")
@require_auth
@permission_required("SUPPLIERS_VIEW")
def api_search():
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
# 12) UPDATE FULL (Global Edit Modal)
# ============================================================
@bp.post("/update-full/<int:supplier_id>")
@require_auth
@permission_required("SUPPLIERS_EDIT")
def api_update_full(supplier_id):
    from models.suppliers import Supplier
    from extensions import db

    data = request.get_json() or {}

    supplier = Supplier.query.get(supplier_id)
    if not supplier:
        return {"ok": False, "error": "Supplier not found"}, 404

    supplier.name = data.get("name", supplier.name)
    supplier.phone = data.get("phone", supplier.phone)

    db.session.commit()

    return {"ok": True}