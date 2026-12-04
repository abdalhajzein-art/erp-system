from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required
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
    get_warehouse_top_items,
)

from modules.warehouses.models.warehouses_model import Warehouse
from extensions import db

bp = Blueprint(
    "warehouses",
    __name__,
    url_prefix="/warehouses",
    template_folder="../templates/warehouses",
    static_folder="../static/warehouses",
    static_url_path="/static/warehouses"
)


# ============================================================
# صفحات العرض الأساسية
# ============================================================

@bp.get("/")
@login_required
@permission_required("warehouses.view")
def index():
    page = request.args.get("page", 1, type=int)
    show = request.args.get("show", "active")

    warehouses = list_warehouses(page=page, per_page=20, show=show)
    return render_template("warehouses/index.html", warehouses=warehouses)


@bp.get("/add")
@login_required
@permission_required("warehouses.add")
def add_page():
    return render_template("warehouses/add.html")


@bp.post("/add")
@login_required
@permission_required("warehouses.add")
def add_save():
    data = {
        "name": request.form.get("name"),
        "location": request.form.get("location"),
    }

    try:
        create_warehouse(data)
        flash("تمت إضافة المستودع بنجاح", "success")
        return redirect(url_for("warehouses.index"))
    except Exception:
        flash("حدث خطأ أثناء إضافة المستودع", "error")
        return redirect(url_for("warehouses.add_page"))


@bp.get("/edit/<int:id>")
@login_required
@permission_required("warehouses.edit")
def edit_page(id):
    warehouse = get_warehouse(id)
    return render_template("warehouses/edit.html", warehouse=warehouse)


@bp.post("/edit/<int:id>")
@login_required
@permission_required("warehouses.edit")
def edit_save(id):
    data = {
        "name": request.form.get("name"),
        "location": request.form.get("location"),
    }

    try:
        update_warehouse(id, data)
        flash("تم تعديل بيانات المستودع", "success")
        return redirect(url_for("warehouses.index"))
    except Exception:
        flash("حدث خطأ أثناء تعديل المستودع", "error")
        return redirect(url_for("warehouses.edit_page", id=id))


@bp.get("/<int:id>")
@login_required
@permission_required("warehouses.view")
def profile(id):
    warehouse = get_warehouse(id)
    return render_template("warehouses/profile.html", warehouse=warehouse)


# ============================================================
# أرشفة / استعادة / حذف نهائي
# ============================================================

@bp.route("/archive/<int:id>", methods=["POST"])
@login_required
@permission_required("warehouses.edit")
def archive_save(id):
    try:
        archive_warehouse(id)
        return {"success": True}
    except Exception as e:
        return {"success": False, "message": str(e)}, 400


@bp.post("/restore/<int:id>")
@login_required
@permission_required("warehouses.edit")
def restore(id):
    try:
        restore_warehouse(id)
        return {"success": True}
    except Exception as e:
        return {"success": False, "message": str(e)}, 400


@bp.post("/delete/<int:id>")
@login_required
@permission_required("warehouses.delete")
def delete_permanent(id):
    try:
        delete_warehouse_permanently(id)
        flash("تم حذف المستودع نهائيًا", "success")
    except ValueError as e:
        flash(str(e), "error")

    return redirect(url_for("warehouses.index", show="archived"))


# ============================================================
# API — LIST
# ============================================================

@bp.get("/api/list")
@login_required
@permission_required("warehouses.view")
def api_list():
    warehouses = list_warehouses(page=1, per_page=9999, show="all")

    return {
        "items": [
            {
                "id": w.id,
                "name": w.name,
                "is_archived": w.is_archived
            }
            for w in warehouses.items
        ]
    }


# ============================================================
# 🔥 FullView APIs
# ============================================================

# 1) DETAILS
@bp.get("/api/details/<int:warehouse_id>")
@login_required
@permission_required("warehouses.view")
def api_warehouse_details(warehouse_id):
    data = get_warehouse_overview(warehouse_id)
    return {"ok": True, "warehouse": data}


# 2) STATS
@bp.get("/api/stats/<int:warehouse_id>")
@login_required
@permission_required("warehouses.view")
def api_warehouse_stats(warehouse_id):
    data = get_warehouse_stats(warehouse_id)
    return {"ok": True, "stats": data}


# 3) LAST ORDERS
@bp.get("/api/last-orders/<int:warehouse_id>")
@login_required
@permission_required("warehouses.view")
def api_warehouse_last_orders(warehouse_id):
    data = get_warehouse_last_orders(warehouse_id)
    return {"ok": True, "orders": data}


# 4) TOP SUPPLIERS
@bp.get("/api/top-suppliers/<int:warehouse_id>")
@login_required
@permission_required("warehouses.view")
def api_warehouse_top_suppliers(warehouse_id):
    data = get_warehouse_top_suppliers(warehouse_id)
    return {"ok": True, "suppliers": data}


# 5) TOP ITEMS
@bp.get("/api/top-items/<int:warehouse_id>")
@login_required
@permission_required("warehouses.view")
def api_warehouse_top_items(warehouse_id):
    data = get_warehouse_top_items(warehouse_id)
    return {"ok": True, "items": data}


# ============================================================
# 🔥 API — UPDATE (Global Edit Modal)
# ============================================================

@bp.route("/api/update/<int:warehouse_id>", methods=["POST"])
@login_required
@permission_required("warehouses.edit")
def api_update_warehouse(warehouse_id):
    data = request.get_json()

    warehouse = Warehouse.query.get(warehouse_id)
    if not warehouse:
        return jsonify({"ok": False, "error": "Warehouse not found"}), 404

    warehouse.name = data.get("name", warehouse.name)
    warehouse.location = data.get("location", warehouse.location)

    db.session.commit()

    return jsonify({"ok": True})