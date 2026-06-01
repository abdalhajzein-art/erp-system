from flask import Blueprint, request, jsonify
from rbac.middleware.access_control import permission_required

from modules.warehouses.services.warehouses_service import (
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

from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.items.models.items_model import Item
from extensions import db

bp = Blueprint("warehouses_api", __name__, url_prefix="/api/warehouses")


# ============================================================
#   1) LIST (مع دعم pagination)
# ============================================================
@bp.get("")
@permission_required("warehouses.view")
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
                "is_archived": w.is_archived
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
@permission_required("warehouses.view")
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
            "is_archived": warehouse.is_archived
        }
    }


# ============================================================
#   3) CREATE
# ============================================================
@bp.post("")
@permission_required("warehouses.add")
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
@permission_required("warehouses.edit")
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
@permission_required("warehouses.edit")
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
@permission_required("warehouses.edit")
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
@permission_required("warehouses.delete")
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
@permission_required("warehouses.view")
def api_overview(id):
    return {"ok": True, "warehouse": get_warehouse_overview(id)}


# ============================================================
#   9) FULLVIEW — STATS
# ============================================================
@bp.get("/stats/<int:id>")
@permission_required("warehouses.view")
def api_stats(id):
    return {"ok": True, "stats": get_warehouse_stats(id)}


# ============================================================
#   10) FULLVIEW — LAST ORDERS
# ============================================================
@bp.get("/last-orders/<int:id>")
@permission_required("warehouses.view")
def api_last_orders(id):
    return {"ok": True, "orders": get_warehouse_last_orders(id)}


# ============================================================
#   11) FULLVIEW — TOP SUPPLIERS
# ============================================================
@bp.get("/top-suppliers/<int:id>")
@permission_required("warehouses.view")
def api_top_suppliers(id):
    return {"ok": True, "suppliers": get_warehouse_top_suppliers(id)}


# ============================================================
#   12) FULLVIEW — TOP ITEMS
# ============================================================
@bp.get("/top-items/<int:id>")
@permission_required("warehouses.view")
def api_top_items(id):
    return {"ok": True, "items": get_warehouse_top_items(id)}


# ============================================================
#   13) UPDATE (Global Edit Modal)
# ============================================================
@bp.post("/update-full/<int:id>")
@permission_required("warehouses.edit")
def api_update_full(id):
    data = request.get_json() or {}

    warehouse = Warehouse.query.get(id)
    if not warehouse:
        return {"ok": False, "error": "Warehouse not found"}, 404

    warehouse.name = data.get("name", warehouse.name)
    warehouse.location = data.get("location", warehouse.location)

    db.session.commit()

    return {"ok": True}
    
# ============================================================
#   14) SEARCH (للمودالات والبحث السريع)
# ============================================================
@bp.get("/search")
@permission_required("warehouses.view")
def api_search():
    q = request.args.get("q", "").strip()

    if not q:
        warehouses = Warehouse.query.order_by(Warehouse.name).limit(20).all()
    else:
        q_like = f"%{q}%"
        warehouses = Warehouse.query.filter(
            Warehouse.name.ilike(q_like) |
            Warehouse.location.ilike(q_like)
        ).order_by(Warehouse.name).limit(20).all()

    items = [
        {
            "id": w.id,
            "name": w.name or "",
            "location": w.location or ""
        }
        for w in warehouses
    ]

    return {"ok": True, "items": items}    
# ============================================================
#   FULL VIEW — REQUIRED BY SOListing SMART CARD
# ============================================================
@bp.get("/<int:id>/full")
@permission_required("warehouses.view")
def api_full(id):
    overview = get_warehouse_overview(id)
    stats = get_warehouse_stats(id)
    last_orders_raw = get_warehouse_last_orders(id)
    top_items = get_warehouse_top_items(id)
    top_suppliers = get_warehouse_top_suppliers(id)

    if not overview:
        return {"ok": False, "error": "not_found"}, 404

    # نحول شكل أوامر الشراء لشكل أوامر البيع اللي الواجهة تتوقعه
    last_sales_orders = [
        {
            "id": o.get("po_id"),
            "order_date": o.get("order_date"),
            "total_amount": o.get("grand_total"),
        }
        for o in last_orders_raw
    ]

    stats_fixed = {
        **stats,
        "total_sold_qty": stats.get("total_sold_qty", 0),
        "sales_orders_count": stats.get("sales_orders_count", 0),
        "customers_count": stats.get("customers_count", 0),
    }

    return {
        "ok": True,
        "warehouse": {
            **overview,
            "status": overview.get("status", "active"),
            "stats": stats_fixed,
            "relations": {
                "last_sales_orders": last_sales_orders,
                "top_items": top_items,
                "top_suppliers": top_suppliers,
                "top_customers": [],
                "last_deliveries": [],
            },
        },
    }
    
# ============================================================
#   DROPDOWN — قائمة المستودعات بدون pagination
# ============================================================
@bp.get("/dropdown")
@permission_required("warehouses.view")
def api_dropdown():
    warehouses = Warehouse.query.filter_by(is_archived=False).order_by(Warehouse.name).all()

    return {
        "ok": True,
        "items": [
            {
                "id": w.id,
                "name": w.name
            }
            for w in warehouses
        ]
    }    
    
# ============================================================
#   15) ITEMS IN WAREHOUSE — الأصناف داخل المستودع
# ============================================================
@bp.get("/<int:id>/items")
@permission_required("warehouses.view")
def api_items_in_warehouse(id):
    # 1) جلب كل الأصناف الموجودة فعليًا في هذا المستودع
    inventory_items = InventoryItem.query.filter_by(warehouse_id=id).all()

    result = []

    for inv in inventory_items:
        item = Item.query.get(inv.item_id)

        # 2) جلب آخر حركة للصنف داخل هذا المستودع
        last_move = (
            StockMovement.query
            .filter_by(item_id=inv.item_id, warehouse_id=id)
            .order_by(StockMovement.created_at.desc())
            .first()
        )

        result.append({
            "item_id": item.id,
            "name": item.name,
            "code": item.code or "",
            "qty": inv.on_hand,
            "last_movement": last_move.created_at.strftime("%Y-%m-%d %H:%M")
                if last_move else None
        })

    return {"ok": True, "items": result}    