from flask import Blueprint, request, jsonify, render_template, redirect, url_for, flash

from .services import (
    create_stock_movement,
    create_stock_transfer,
    orm_movements,
    orm_transfers,
    adjust_stock,
    correct_stock,
)
from models.items import Item
from models.warehouses import Warehouse

bp = Blueprint("stock", __name__, url_prefix="/stock")


# ============================
#   صفحات HTML
# ============================

@bp.route("/movements/view")
def view_movements():
    movements = orm_movements()
    return render_template("stock/movements.html", movements=movements)


@bp.route("/transfers/view")
def view_transfers():
    transfers = orm_transfers()
    return render_template("stock/transfers.html", transfers=transfers)


@bp.route("/transfer/new")
def new_transfer():
    products = Item.query.all()
    warehouses = Warehouse.query.all()
    return render_template("stock/transfer.html", products=products, warehouses=warehouses)


@bp.route("/transfer/create", methods=["POST"])
def create_transfer_html():
    data = {
        "item_id": request.form.get("item_id"),
        "from_warehouse_id": request.form.get("from_warehouse_id"),
        "to_warehouse_id": request.form.get("to_warehouse_id"),
        "quantity": request.form.get("quantity"),
        "note": request.form.get("note"),
    }

    try:
        create_stock_transfer(data)
        flash("تم تنفيذ التحويل بنجاح", "success")
        return redirect(url_for("stock.view_transfers"))

    except Exception:
        flash("حدث خطأ أثناء تنفيذ التحويل", "error")
        return redirect(url_for("stock.new_transfer"))


# ============================
#   إضافة حركة مخزون (IN / OUT)
# ============================

@bp.route("/movement/new")
def new_movement():
    products = Item.query.all()
    warehouses = Warehouse.query.all()
    return render_template("stock/movement_add.html", products=products, warehouses=warehouses)


@bp.route("/movement/create", methods=["POST"])
def create_movement_html():
    data = {
        "item_id": request.form.get("item_id"),
        "warehouse_id": request.form.get("warehouse_id"),
        "movement_type": request.form.get("movement_type"),
        "quantity": request.form.get("quantity"),
        "note": request.form.get("note"),
    }

    try:
        create_stock_movement(data)
        flash("تمت إضافة الحركة بنجاح", "success")
        return redirect(url_for("stock.view_movements"))

    except Exception:
        flash("حدث خطأ أثناء إضافة الحركة", "error")
        return redirect(url_for("stock.new_movement"))


# ============================
#   NEW: صفحة الجرد (Adjust)
# ============================

@bp.route("/adjust")
def adjust_page():
    products = Item.query.all()
    warehouses = Warehouse.query.all()
    return render_template("stock/adjust.html", products=products, warehouses=warehouses)


@bp.route("/adjust/apply", methods=["POST"])
def adjust_apply():
    data = {
        "item_id": request.form.get("item_id"),
        "warehouse_id": request.form.get("warehouse_id"),
        "actual_qty": request.form.get("actual_qty"),
    }

    try:
        adjust_stock(data)
        flash("تم تنفيذ الجرد بنجاح", "success")
    except Exception:
        flash("حدث خطأ أثناء تنفيذ الجرد", "error")

    return redirect(url_for("stock.adjust_page"))


# ============================
#   NEW: صفحة التصحيح (Correct)
# ============================

@bp.route("/correct")
def correct_page():
    products = Item.query.all()
    warehouses = Warehouse.query.all()
    return render_template("stock/correct.html", products=products, warehouses=warehouses)


@bp.route("/correct/apply", methods=["POST"])
def correct_apply():
    data = {
        "item_id": request.form.get("item_id"),
        "warehouse_id": request.form.get("warehouse_id"),
        "new_qty": request.form.get("new_qty"),
    }

    try:
        correct_stock(data)
        flash("تم تصحيح الكمية بنجاح", "success")
    except Exception:
        flash("حدث خطأ أثناء التصحيح", "error")

    return redirect(url_for("stock.correct_page"))
# ============================
#   تقرير المخزون
# ============================

@bp.route("/report")
def stock_report():
    item_id = request.args.get("item_id")
    warehouse_id = request.args.get("warehouse_id")

    filters = {
        "item_id": item_id if item_id else None,
        "warehouse_id": warehouse_id if warehouse_id else None,
    }

    from .services import report_stock

    report = report_stock(filters)

    items = Item.query.all()
    warehouses = Warehouse.query.all()

    return render_template(
        "stock/report.html",
        report=report,
        items=items,
        warehouses=warehouses,
        selected_item=item_id,
        selected_warehouse=warehouse_id,
    )    