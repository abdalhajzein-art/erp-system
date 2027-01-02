from flask import Blueprint, render_template, request, redirect, url_for, flash, Response, send_file, g
from flask_login import login_required
from rbac.middleware.access_control import permission_required

from modules.suppliers.models.suppliers_model import Supplier
from modules.warehouses.models.warehouses_model import Warehouse
from modules.items.models.items_model import Item
from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

# خدمات أوامر الشراء الأساسية
from modules.purchase_orders.services.purchase_orders_service import (
    list_purchase_orders,
    get_purchase_order,
    create_purchase_order,
    update_purchase_order,
    delete_purchase_order,
    add_purchase_order_item,
    update_purchase_order_item,
    delete_purchase_order_item,
)

# Workflow (اعتماد / إلغاء / استلام)
from modules.purchase_orders.services.workflow_service import (
    approve_purchase_order,
    cancel_purchase_order,
    receive_purchase_order,
)

# التقارير + التصدير
from modules.purchase_orders.services.report_service import (
    report_purchases,
    export_purchases_to_excel,
)

bp = Blueprint(
    "purchase_orders",
    __name__,
    url_prefix="/purchase-orders",
    template_folder="../templates/purchase_orders",
    static_folder="../static/purchase_orders",
    static_url_path="/static/purchase_orders"
)

# ============================================================
#   عرض قائمة أوامر الشراء
# ============================================================

@bp.route("/")
@login_required
@permission_required("purchase_orders.view")
def index():
    from flask import session
    from flask_login import current_user
    tenant_id = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)

    if tenant_id is not None:
        orders = PurchaseOrder.query.filter_by(tenant_id=int(tenant_id)).order_by(PurchaseOrder.id.desc()).all()
        suppliers = Supplier.query.filter_by(tenant_id=int(tenant_id)).all()
        warehouses = Warehouse.query.filter_by(tenant_id=int(tenant_id)).all()
    else:
        orders = []
        suppliers = []
        warehouses = []

    supplier_map = {s.id: getattr(s, "name", f"#{s.id}") for s in suppliers}
    po_stats = {
        "total": len(orders),
        "draft": sum(1 for o in orders if (getattr(o, "status", "") or "").lower() in ("draft", "pending", "pending_approval", "submitted")),
        "approved": sum(1 for o in orders if (getattr(o, "status", "") or "").lower() == "approved"),
        "received": sum(1 for o in orders if (getattr(o, "status", "") or "").lower() in ("received", "completed", "done")),
        "value": sum(float(getattr(o, "total_amount", 0) or 0) for o in orders),
    }

    return render_template(
        "purchase_orders/index.html",
        orders=orders,
        suppliers=suppliers,
        warehouses=warehouses,
        supplier_map=supplier_map,
        po_stats=po_stats,
    )

# ============================================================
#   إنشاء أمر شراء
# ============================================================

@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("purchase_orders.add")
def add():
    suppliers = Supplier.query.all()
    warehouses = Warehouse.query.all()

    if request.method == "POST":
        data = {
            "supplier_id": request.form.get("supplier_id"),
            "warehouse_id": request.form.get("warehouse_id"),
            "notes": request.form.get("notes"),
        }

        order_id = create_purchase_order(data)
        flash("تم إنشاء أمر الشراء", "success")
        return redirect(url_for("purchase_orders.edit", id=order_id))

    # القالب جزء لمودال المعالج (يفتح من صفحة الفهرس) وليس صفحة مستقلة — أعد التوجيه بدل صفحة بيضاء
    return redirect(url_for("purchase_orders.index"))


@bp.post("/api/create")
@login_required
@permission_required("purchase_orders.add")
def api_create_from_ui():
    data = request.get_json() or {}

    order = data.get("order") or {}

    supplier_id = order.get("supplier_id")
    warehouse_id = order.get("warehouse_id")
    notes = order.get("notes")

    if not supplier_id or not warehouse_id:
        return {"ok": False, "msg": "missing_fields"}, 400

    new_id = create_purchase_order({
        "supplier_id": supplier_id,
        "warehouse_id": warehouse_id,
        "notes": notes,
    })

    return {"ok": True, "id": new_id}

# ============================================================
#   تعديل أمر شراء
# ============================================================

@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("purchase_orders.edit")
def edit(id):
    order = get_purchase_order(id)

    suppliers = Supplier.query.all()
    warehouses = Warehouse.query.all()
    items = Item.query.all()

    if request.method == "POST":
        data = {
            "supplier_id": request.form.get("supplier_id"),
            "warehouse_id": request.form.get("warehouse_id"),
            "notes": request.form.get("notes"),
        }

        update_purchase_order(id, data)
        flash("تم تحديث أمر الشراء", "success")
        return redirect(url_for("purchase_orders.edit", id=id))

    return render_template(
        "purchase_orders/edit.html",
        order=order,
        suppliers=suppliers,
        warehouses=warehouses,
        items=items,
    )

# ============================================================
#   عرض أمر شراء
# ============================================================

@bp.route("/view/<int:id>")
@login_required
@permission_required("purchase_orders.view")
def view(id):
    order = get_purchase_order(id)
    suppliers = Supplier.query.all()
    warehouses = Warehouse.query.all()
    items = Item.query.all()

    return render_template(
        "purchase_orders/view.html",
        order=order,
        suppliers=suppliers,
        warehouses=warehouses,
        items=items,
    )

# ============================================================
#   حذف أمر شراء
# ============================================================

@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("purchase_orders.delete")
def delete(id):
    delete_purchase_order(id)
    flash("تم حذف أمر الشراء", "success")
    return redirect(url_for("purchase_orders.index"))

# ============================================================
#   عناصر أمر الشراء
# ============================================================

@bp.route("/<int:order_id>/items/add", methods=["POST"])
@login_required
@permission_required("purchase_orders.edit")
def add_item(order_id):
    data = {
        "item_id": request.form.get("item_id"),
        "quantity": request.form.get("quantity"),
        "unit_price": request.form.get("unit_price"),
    }

    add_purchase_order_item(order_id, data)
    flash("تم إضافة العنصر", "success")
    return redirect(url_for("purchase_orders.edit", id=order_id))


@bp.route("/<int:order_id>/items/<int:item_id>/update", methods=["POST"])
@login_required
@permission_required("purchase_orders.edit")
def update_item(order_id, item_id):
    data = {
        "quantity": request.form.get("quantity"),
        "unit_price": request.form.get("unit_price"),
    }

    update_purchase_order_item(item_id, data)
    flash("تم تحديث العنصر", "success")
    return redirect(url_for("purchase_orders.edit", id=order_id))


@bp.route("/<int:order_id>/items/<int:item_id>/delete", methods=["POST"])
@login_required
@permission_required("purchase_orders.edit")
def delete_item(order_id, item_id):
    delete_purchase_order_item(item_id)
    flash("تم حذف العنصر", "success")
    return redirect(url_for("purchase_orders.edit", id=order_id))

# ============================================================
#   إدارة الحالات (Workflow)
# ============================================================

@bp.route("/confirm/<int:id>", methods=["POST"])
@login_required
@permission_required("purchase_orders.edit")
def confirm(id):
    try:
        approve_purchase_order(id)
        flash("تم اعتماد أمر الشراء", "success")
    except Exception:
        flash("لا يمكن اعتماد هذا الطلب", "danger")
    return redirect(url_for("purchase_orders.edit", id=id))


@bp.route("/receive/<int:id>", methods=["POST"])
@login_required
@permission_required("purchase_orders.edit")
def receive(id):
    try:
        receive_purchase_order(id, receiving_lines=None)
        flash("تم استلام الطلب وإضافة المخزون", "success")
    except Exception:
        flash("لا يمكن استلام هذا الطلب", "danger")
    return redirect(url_for("purchase_orders.edit", id=id))


@bp.route("/cancel/<int:id>", methods=["POST"])
@login_required
@permission_required("purchase_orders.edit")
def cancel(id):
    try:
        cancel_purchase_order(id)
        flash("تم إلغاء أمر الشراء", "success")
    except Exception:
        flash("لا يمكن إلغاء هذا الطلب", "danger")
    return redirect(url_for("purchase_orders.edit", id=id))

# ============================================================
#   تقرير المشتريات (HTML)
# ============================================================

@bp.route("/report")
@login_required
@permission_required("purchase_orders.view")
def purchases_report():
    supplier_id = request.args.get("supplier_id")
    warehouse_id = request.args.get("warehouse_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "supplier_id": supplier_id or None,
        "warehouse_id": warehouse_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    report, total = report_purchases(filters)

    suppliers = Supplier.query.all()
    warehouses = Warehouse.query.all()

    # 🔧 الإحصاءات التي يعرضها القالب (stats.*) — كانت مفقودة من الرندر
    # ما بعد الريفاكتور فكانت الصفحة تنهار (UndefinedError: stats)
    stats = {
        "total_orders": len(report),
        "total_amount": float(total or 0),
        "draft": sum(1 for r in report if (r.get("status") or "") == "draft"),
        "approved": sum(1 for r in report if (r.get("approval_status") or "") == "approved"),
        "received": sum(1 for r in report if (r.get("status") or "") == "received"),
        "cancelled": sum(1 for r in report if (r.get("status") or "") == "cancelled"),
    }

    return render_template(
        "purchase_orders/report.html",
        report=report,
        total=total,
        stats=stats,
        suppliers=suppliers,
        warehouses=warehouses,
        selected_supplier=supplier_id,
        selected_warehouse=warehouse_id,
        date_from=date_from,
        date_to=date_to,
    )

# ============================================================
#   تصدير Excel
# ============================================================

@bp.route("/report/export_excel")
@login_required
@permission_required("purchase_orders.view")
def export_excel():
    supplier_id = request.args.get("supplier_id")
    warehouse_id = request.args.get("warehouse_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "supplier_id": supplier_id or None,
        "warehouse_id": warehouse_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    wb = export_purchases_to_excel(filters)

    from io import BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="purchases_report.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# ============================================================
#   API البحث الذكي
# ============================================================

@bp.route("/api/purchase-orders/search")
@login_required
def api_search():
    from modules.purchase_orders.services.search_service import list_purchase_orders
    
    filters = {
        "q": request.args.get("q", ""),
        "supplier": request.args.get("supplier"),
        "warehouse": request.args.get("warehouse"),
        "status": request.args.get("status"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
    }
    
    results = list_purchase_orders(filters)
    return {"ok": True, "items": results}

# ============================================================
#   تصدير أمر شراء مفرد Excel (المرحلة 6)
# ============================================================

@bp.route("/<int:order_id>/export/excel")
@login_required
@permission_required("purchase_orders.view")
def export_order_excel(order_id):
    from modules.purchase_orders.services.report_service import export_purchase_order_excel
    from modules.reports.services.excel_export import workbook_bytes

    wb = export_purchase_order_excel(order_id)
    return send_file(
        workbook_bytes(wb),
        as_attachment=True,
        download_name=f"purchase_order_{order_id}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
