from flask import Blueprint, request, jsonify
from utils.access_control import require_auth, permission_required

from blueprints.warehouses.services import (
    list_warehouses,
    get_warehouse,
    create_warehouse,
    update_warehouse,
    archive_warehouse,
    restore_warehouse,
    delete_warehouse_permanently,
    get_warehouse_overview,
    get_warehouse_stats,
    get_warehouse_last_orders,
    get_warehouse_top_suppliers,
    get_warehouse_top_items
)

from models import Warehouse
from extensions import db

bp = Blueprint("warehouses_api", __name__, url_prefix="/api/warehouses")


# ============================================================
#   1) LIST (مع دعم pagination)
# ============================================================
@bp.get("")
@require_auth
@permission_required("WAREHOUSES_VIEW")
def api_list():
    page = request.args.get("page", 1, type=int)
    show = request.args.get("show", "active")

    warehouses = list_warehouses(page=page, per_page=20, show=show)

    return {
        "ok": True,
        "items": [
            {
                "id": w.id,
                "name": w.name,
                "location": w.location,
                "archived": w.archived
            }
            for w in warehouses.items
        ],
        "page": warehouses.page,
        "pages": warehouses.pages,
        "total": warehouses.total
    }


# ============================================================
#   2) DETAILS
# ============================================================
@bp.get("/<int:id>")
@require_auth
@permission_required("WAREHOUSES_VIEW")
def api_details(id):
    warehouse = get_warehouse(id)
    if not warehouse:
        return {"ok": False, "error": "not_found"}, 404

    return {
        "ok": True,
        "warehouse": {
            "id": warehouse.id,
            "name": warehouse.name,
            "location": warehouse.location,
            "archived": warehouse.archived
        }
    }


# ============================================================
#   3) CREATE
# ============================================================
@bp.post("")
@require_auth
@permission_required("WAREHOUSES_ADD")
def api_create():
    data = request.get_json() or {}

    try:
        new_id = create_warehouse(data)
        return {"ok": True, "id": new_id}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   4) UPDATE
# ============================================================
@bp.put("/<int:id>")
@require_auth
@permission_required("WAREHOUSES_EDIT")
def api_update(id):
    data = request.get_json() or {}

    try:
        update_warehouse(id, data)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   5) ARCHIVE
# ============================================================
@bp.post("/archive/<int:id>")
@require_auth
@permission_required("WAREHOUSES_EDIT")
def api_archive(id):
    try:
        archive_warehouse(id)
        return {"ok": True}
    except ValueError as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   6) RESTORE
# ============================================================
@bp.post("/restore/<int:id>")
@require_auth
@permission_required("WAREHOUSES_EDIT")
def api_restore(id):
    try:
        restore_warehouse(id)
        return {"ok": True}
    except ValueError as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   7) DELETE PERMANENTLY
# ============================================================
@bp.delete("/<int:id>")
@require_auth
@permission_required("WAREHOUSES_DELETE")
def api_delete(id):
    try:
        delete_warehouse_permanently(id)
        return {"ok": True}
    except ValueError as e:
        return {"ok": False, "error": str(e)}, 400


# ============================================================
#   8) FULLVIEW — OVERVIEW
# ============================================================
@bp.get("/overview/<int:id>")
@require_auth
@permission_required("WAREHOUSES_VIEW")
def api_overview(id):
    return {"ok": True, "warehouse": get_warehouse_overview(id)}


# ============================================================
#   9) FULLVIEW — STATS
# ============================================================
@bp.get("/stats/<int:id>")
@require_auth
@permission_required("WAREHOUSES_VIEW")
def api_stats(id):
    return {"ok": True, "stats": get_warehouse_stats(id)}


# ============================================================
#   10) FULLVIEW — LAST ORDERS
# ============================================================
@bp.get("/last-orders/<int:id>")
@require_auth
@permission_required("WAREHOUSES_VIEW")
def api_last_orders(id):
    return {"ok": True, "orders": get_warehouse_last_orders(id)}


# ============================================================
#   11) FULLVIEW — TOP SUPPLIERS
# ============================================================
@bp.get("/top-suppliers/<int:id>")
@require_auth
@permission_required("WAREHOUSES_VIEW")
def api_top_suppliers(id):
    return {"ok": True, "suppliers": get_warehouse_top_suppliers(id)}


# ============================================================
#   12) FULLVIEW — TOP ITEMS
# ============================================================
@bp.get("/top-items/<int:id>")
@require_auth
@permission_required("WAREHOUSES_VIEW")
def api_top_items(id):
    return {"ok": True, "items": get_warehouse_top_items(id)}


# ============================================================
#   13) UPDATE (Global Edit Modal)
# ============================================================
@bp.post("/update-full/<int:id>")
@require_auth
@permission_required("WAREHOUSES_EDIT")
def api_update_full(id):
    data = request.get_json() or {}

    warehouse = Warehouse.query.get(id)
    if not warehouse:
        return {"ok": False, "error": "Warehouse not found"}, 404

    warehouse.name = data.get("name", warehouse.name)
    warehouse.location = data.get("location", warehouse.location)

    db.session.commit()

    return {"ok": True}