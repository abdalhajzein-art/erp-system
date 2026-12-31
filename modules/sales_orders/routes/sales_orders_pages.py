from flask import Blueprint, render_template, request, redirect, url_for, flash, Response, send_file, g
from flask_login import login_required
from rbac.middleware.access_control import permission_required

from modules.customers.models.customers_model import Customer
from modules.warehouses.models.warehouses_model import Warehouse
from modules.items.models.items_model import Item
from modules.sales_orders.models.sales_orders_model import SalesOrder

# خدمات أوامر البيع الأساسية
from modules.sales_orders.services.sales_orders_service import (
    list_sales_orders,
    get_sales_order,
    create_sales_order,
    update_sales_order,
    delete_sales_order,
    add_sales_order_item,
    update_sales_order_item,
    delete_sales_order_item,
)

# Workflow (اعتماد / إلغاء / شحن)
from modules.sales_orders.services.workflow_service import (
    approve_sales_order,
    cancel_sales_order,
    ship_sales_order,
)

# التقارير + التصدير
from modules.sales_orders.services.report_service import (
    report_sales,
    export_sales_to_excel,
)

bp = Blueprint(
    "sales_orders",
    __name__,
    url_prefix="/sales-orders",
    template_folder="../templates/sales_orders",
    static_folder="../static/sales_orders",
    static_url_path="/static/sales_orders"
)

# ============================================================
#   عرض قائمة أوامر البيع
# ============================================================

@bp.route("/")
@login_required
@permission_required("sales_orders.view")
def index():
    from flask import session
    from flask_login import current_user
    tenant_id = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)

    if tenant_id is not None:
        orders = SalesOrder.query.filter_by(tenant_id=int(tenant_id)).order_by(SalesOrder.id.desc()).all()
        customers = Customer.query.filter_by(tenant_id=int(tenant_id)).all()
        warehouses = Warehouse.query.filter_by(tenant_id=int(tenant_id)).all()
    else:
        orders = []
        customers = []
        warehouses = []

    customer_map = {c.id: getattr(c, "name", f"#{c.id}") for c in customers}
    so_stats = {
        "total": len(orders),
        "draft": sum(1 for o in orders if (getattr(o, "status", "") or "").lower() in ("draft", "pending", "pending_approval", "submitted")),
        "approved": sum(1 for o in orders if (getattr(o, "status", "") or "").lower() == "approved"),
        "shipped": sum(1 for o in orders if (getattr(o, "status", "") or "").lower() in ("shipped", "completed", "done")),
        "value": sum(float(getattr(o, "total_amount", 0) or 0) for o in orders),
    }

    return render_template(
        "sales_orders/index.html",
        orders=orders,
        customers=customers,
        warehouses=warehouses,
        customer_map=customer_map,
        so_stats=so_stats,
    )

# ============================================================
#   إنشاء أمر بيع
# ============================================================

@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("sales_orders.add")
def add():
    customers = Customer.query.all()
    warehouses = Warehouse.query.all()

    if request.method == "POST":
        data = {
            "customer_id": request.form.get("customer_id"),
            "warehouse_id": request.form.get("warehouse_id"),
            "notes": request.form.get("notes"),
        }

        order_id = create_sales_order(data)
        flash("تم إنشاء أمر البيع", "success")
        return redirect(url_for("sales_orders.edit", id=order_id))

    # القالب جزء لمودال المعالج (يفتح من صفحة الفهرس) وليس صفحة مستقلة — أعد التوجيه بدل صفحة بيضاء
    return redirect(url_for("sales_orders.index"))
    
@bp.post("/api/create")
@login_required
@permission_required("sales_orders.add")
def api_create_from_ui():
    from modules.sales_orders.services.sales_orders_service import create_sales_order

    data = request.get_json() or {}

    order = data.get("order") or {}

    customer_id = order.get("customer_id")
    warehouse_id = order.get("warehouse_id")
    notes = order.get("notes")

    if not customer_id or not warehouse_id:
        return {"ok": False, "msg": "missing_fields"}, 400

    new_id = create_sales_order({
        "customer_id": customer_id,
        "warehouse_id": warehouse_id,
        "notes": notes,
    })

    return {"ok": True, "id": new_id}
    
# ============================================================
#   تعديل أمر بيع
# ============================================================

@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("sales_orders.edit")
def edit(id):
    order = get_sales_order(id)

    customers = Customer.query.all()
    warehouses = Warehouse.query.all()
    items = Item.query.all()

    if request.method == "POST":
        data = {
            "customer_id": request.form.get("customer_id"),
            "warehouse_id": request.form.get("warehouse_id"),
            "notes": request.form.get("notes"),
        }

        update_sales_order(id, data)
        flash("تم تحديث أمر البيع", "success")
        return redirect(url_for("sales_orders.edit", id=id))

    return render_template(
        "sales_orders/edit.html",
        order=order,
        customers=customers,
        warehouses=warehouses,
        items=items,
    )

# ============================================================
#   عرض أمر بيع
# ============================================================

@bp.route("/view/<int:id>")
@login_required
@permission_required("sales_orders.view")
def view(id):
    order = get_sales_order(id)
    customers = Customer.query.all()
    warehouses = Warehouse.query.all()
    items = Item.query.all()

    return render_template(
        "sales_orders/view.html",
        order=order,
        customers=customers,
        warehouses=warehouses,
        items=items,
    )

# ============================================================
#   حذف أمر بيع
# ============================================================

@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@permission_required("sales_orders.delete")
def delete(id):
    delete_sales_order(id)
    flash("تم حذف أمر البيع", "success")
    return redirect(url_for("sales_orders.index"))

# ============================================================
#   عناصر أمر البيع
# ============================================================

@bp.route("/<int:order_id>/items/add", methods=["POST"])
@login_required
@permission_required("sales_orders.edit")
def add_item(order_id):
    data = {
        "item_id": request.form.get("item_id"),
        "quantity": request.form.get("quantity"),
        "unit_price": request.form.get("unit_price"),
    }

    add_sales_order_item(order_id, data)
    flash("تم إضافة العنصر", "success")
    return redirect(url_for("sales_orders.edit", id=order_id))


@bp.route("/<int:order_id>/items/<int:item_id>/update", methods=["POST"])
@login_required
@permission_required("sales_orders.edit")
def update_item(order_id, item_id):
    data = {
        "quantity": request.form.get("quantity"),
        "unit_price": request.form.get("unit_price"),
    }

    update_sales_order_item(item_id, data)
    flash("تم تحديث العنصر", "success")
    return redirect(url_for("sales_orders.edit", id=order_id))


@bp.route("/<int:order_id>/items/<int:item_id>/delete", methods=["POST"])
@login_required
@permission_required("sales_orders.edit")
def delete_item(order_id, item_id):
    delete_sales_order_item(item_id)
    flash("تم حذف العنصر", "success")
    return redirect(url_for("sales_orders.edit", id=order_id))

# ============================================================
#   إدارة الحالات (Workflow)
# ============================================================

@bp.route("/confirm/<int:id>", methods=["POST"])
@login_required
@permission_required("sales_orders.edit")
def confirm(id):
    try:
        approve_sales_order(id)
        flash("تم اعتماد أمر البيع", "success")
    except Exception:
        flash("لا يمكن اعتماد هذا الطلب", "danger")
    return redirect(url_for("sales_orders.edit", id=id))


@bp.route("/deliver/<int:id>", methods=["POST"])
@login_required
@permission_required("sales_orders.edit")
def deliver(id):
    """
    هنا نستخدم محرك الشحن الاحترافي لاحقاً.
    حالياً نستدعي ship_sales_order بشحنة كاملة (أو من المحرك).
    """
    try:
        # لاحقاً: استدعِ محرك الـ Delivery ليبني shipment_lines
        ship_sales_order(id, shipped_items=None)
        flash("تم تسليم الطلب وخصم المخزون", "success")
    except Exception:
        flash("لا يمكن تسليم هذا الطلب", "danger")
    return redirect(url_for("sales_orders.edit", id=id))


@bp.route("/cancel/<int:id>", methods=["POST"])
@login_required
@permission_required("sales_orders.edit")
def cancel(id):
    try:
        cancel_sales_order(id)
        flash("تم إلغاء أمر البيع", "success")
    except Exception:
        flash("لا يمكن إلغاء هذا الطلب", "danger")
    return redirect(url_for("sales_orders.edit", id=id))

# ============================================================
#   تقرير المبيعات (HTML)
# ============================================================

@bp.route("/report")
@login_required
@permission_required("sales_orders.view")
def sales_report():
    customer_id = request.args.get("customer_id")
    warehouse_id = request.args.get("warehouse_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "customer_id": customer_id or None,
        "warehouse_id": warehouse_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    report, total = report_sales(filters)

    customers = Customer.query.all()
    warehouses = Warehouse.query.all()

    return render_template(
        "sales_orders/report.html",
        report=report,
        total=total,
        customers=customers,
        warehouses=warehouses,
        selected_customer=customer_id,
        selected_warehouse=warehouse_id,
        date_from=date_from,
        date_to=date_to,
    )

# ============================================================
#   تصدير Excel
# ============================================================

@bp.route("/report/export_excel")
@login_required
@permission_required("sales_orders.view")
def export_excel():
    customer_id = request.args.get("customer_id")
    warehouse_id = request.args.get("warehouse_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "customer_id": customer_id or None,
        "warehouse_id": warehouse_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    wb = export_sales_to_excel(filters)

    from io import BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="sales_report.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# ============================================================
#   تصدير PDF
# ============================================================

@bp.route("/report/pdf")
@login_required
@permission_required("sales_orders.view")
def export_pdf():
    from utils.pdf_engine import ReportPDF
    from datetime import datetime

    customer_id = request.args.get("customer_id")
    warehouse_id = request.args.get("warehouse_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    filters = {
        "customer_id": customer_id or None,
        "warehouse_id": warehouse_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
    }

    report, total = report_sales(filters)

    pdf = ReportPDF(
        title="تقرير المبيعات",
        subtitle="تقرير صادر عن قسم المبيعات"
    )

    summary_rows = [
        ("عدد الطلبات", len(report)),
        ("إجمالي المبيعات", total),
    ]

    headers = ["رقم الطلب", "العميل", "المستودع", "الحالة", "الإجمالي", "تاريخ الطلب"]
    widths  = [25, 40, 35, 28, 25, 33]

    rows = []
    for r in report:
        if r["order_date"]:
            date_str = r["order_date"].strftime("%d.%m.%Y")
            time_str = r["order_date"].strftime("%H:%M")
            full_date = f"{date_str} . {time_str}"
        else:
            full_date = "-"

        rows.append([
            r["id"],
            r["customer_name"],
            r["warehouse_name"],
            r["status"],
            f"{float(r['total_amount']):.2f}",
            full_date,
        ])

    pdf.add_page()
    pdf.add_summary(summary_rows, datetime.now())
    pdf.add_table(headers, widths, rows)

    pdf_bytes = bytes(pdf.output(dest="S"))

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=sales_report.pdf"}
    )
    
# ============================================================
#   API البحث الذكي (المفقود)
# ============================================================
@bp.route("/api/sales-orders/search")
@login_required
def api_search():
    from modules.sales_orders.services.search_service import list_sales_orders
    
    filters = {
        "q": request.args.get("q", ""),
        "customer": request.args.get("customer"),
        "warehouse": request.args.get("warehouse"),
        "status": request.args.get("status"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
    }
    
    results = list_sales_orders(filters)
    return {"ok": True, "items": results}