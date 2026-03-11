from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    Response,
)
from utils.auth_middleware import login_required
from utils.access_control import permission_required

from models.suppliers import Supplier
from models.warehouses import Warehouse
from models.items import Item
from models.purchase_orders import PurchaseOrder

from .services import (
    list_purchase_orders,
    get_purchase_order,
    create_purchase_order,
    update_purchase_order,
    delete_purchase_order,
    add_item_to_order,
    update_order_item,
    delete_order_item,
    approve_order,
    receive_order,
    cancel_order,
    report_purchases,
    get_order_files,
    get_order_timeline,
    get_warehouse_purchase_data,

    # FullView services
    get_purchase_order_details,
    get_purchase_order_extra,
    get_purchase_order_stats,
)

from utils.pdf_engine import ReportPDF
from datetime import datetime
import io


# ============================================================
#   BLUEPRINT
# ============================================================

bp = Blueprint("purchase_orders", __name__, url_prefix="/purchase-orders")


# ============================================================
#   1) الصفحات الأساسية
# ============================================================

@bp.get("/")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def index():
    suppliers = Supplier.query.all()
    warehouses = Warehouse.query.all()
    return render_template("purchase_orders/index.html", suppliers=suppliers, warehouses=warehouses)


@bp.get("/details-modal")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def details_modal():
    return render_template("purchase_orders/details_modal.html")


@bp.get("/unified-view")
@login_required
def unified_view():
    type_ = request.args.get("type")
    id_ = request.args.get("id")
    is_json = request.args.get("json") == "1"

    if not type_ or not id_:
        if is_json:
            return {"ok": False, "error": "invalid_params"}, 400
        return redirect(url_for("purchase_orders.index"))

    # ==========================================
    # 1) العنصر (Item) - الربط مع FullView الجديد
    # ==========================================
    if type_ == "item":
        from blueprints.items.services import get_item_fullview
        try:
            fv = get_item_fullview(id_)
            if not fv:
                return {"ok": False, "error": "item_not_found"}, 404

            overview   = fv.get("overview", {})
            stats      = fv.get("stats", {})
            relations  = fv.get("relations", {})
            prices     = fv.get("prices", [])  # إن وجدت في الخدمة

            suppliers_rel  = relations.get("suppliers", [])
            warehouses_rel = relations.get("warehouses", [])
            last_orders    = relations.get("last_orders", [])

            return {
                "ok": True,
                "details": {
                    "item": {
                        "id": id_,
                        "name": overview.get("name", "-"),
                        "item_name": overview.get("name", "-"),
                        "code": overview.get("code", "-"),
                        "sku": overview.get("sku", "-"),
                        "base_unit": overview.get("base_unit", "-"),
                        "base_price": float(overview.get("base_price") or 0),
                        "cost_price": float(overview.get("cost_price") or 0),
                        "type": overview.get("type", "-"),
                    }
                },
                "stats": {
                    "purchase_count": stats.get("purchase_count", 0),
                    "total_qty": stats.get("total_qty", 0),
                    "avg_price": float(stats.get("avg_price") or 0),
                    "last_price": float(stats.get("last_price") or 0),
                    "suppliers_count": stats.get("suppliers_count", 0),
                    "warehouses_count": stats.get("warehouses_count", 0),
                },
                "lastOrders": {
                    "orders": last_orders
                },
                # لتطابق renderRelations في FullView.js
                "suppliers": {
                    "suppliers": suppliers_rel
                },
                "warehouses": {
                    "warehouses": warehouses_rel
                },
                # لتطابق renderPrices في FullView.js
                "prices": prices,
                "relations": relations,
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}, 500

    # ==========================================
    # 2) المورد (Supplier) - هيكلية موحدة
    # ==========================================
    if type_ == "supplier":
        supplier = Supplier.query.get(id_)
        if not supplier:
            return {"ok": False, "error": "not_found"}, 404

        pos = (
            PurchaseOrder.query
            .filter_by(supplier_id=id_)
            .order_by(PurchaseOrder.order_date.desc())
            .limit(50)
            .all()
        )

        # تجميع الأصناف
        items_map = {}
        warehouses_map = {}

        for po in pos:
            # المستودعات
            if po.warehouse:
                wid = po.warehouse.id
                if wid not in warehouses_map:
                    warehouses_map[wid] = {
                        "name": po.warehouse.name,
                        "po_count": 0,
                        "total_amount": 0,
                    }
                warehouses_map[wid]["po_count"] += 1
                warehouses_map[wid]["total_amount"] += po.grand_total or 0

            # الأصناف
            for it in po.items:
                item = it.item
                if not item:
                    continue
                iid = item.id
                if iid not in items_map:
                    items_map[iid] = {
                        "name": item.name,
                        "total_qty": 0,
                        "last_price": None,
                    }
                items_map[iid]["total_qty"] += it.quantity
                items_map[iid]["last_price"] = it.unit_price

        return {
            "ok": True,
            "details": {
                "supplier": {
                    "id": supplier.id,
                    "name": supplier.name,
                    "supplier_name": supplier.name,
                    "company": getattr(supplier, "company", "-"),
                    "phone": supplier.phone or "-",
                    "email": supplier.email or "-",
                    "address": supplier.address or "-",
                }
            },
            "stats": {
                "po_count": len(pos),
                "total_purchases": float(sum([(p.grand_total or 0) for p in pos])),
                "last_order_date": str(pos[0].order_date) if pos else "-",
            },
            "lastOrders": {
                "orders": [
                    {
                        "po_number": p.po_number,
                        "date": str(p.order_date),
                        "grand_total": float(p.grand_total or 0),
                    }
                    for p in pos
                ]
            },
            # لتطابق renderRelations للمورد
            "topItems": {
                "items": [
                    {
                        "name": v["name"],
                        "total_qty": v["total_qty"],
                        "last_price": v["last_price"],
                    }
                    for v in items_map.values()
                ]
            },
            "warehouses": {
                "warehouses": [
                    {
                        "name": v["name"],
                        "po_count": v["po_count"],
                        "total_amount": v["total_amount"],
                    }
                    for v in warehouses_map.values()
                ]
            },
        }

    # ==========================================
    # 3) المستودع (Warehouse)
    # ==========================================
    if type_ == "warehouse" and is_json:
        return api_warehouse_details(id_)

    return redirect(url_for("purchase_orders.index"))
# ============================================================
#   2) API — قائمة أوامر الشراء
# ============================================================

@bp.get("/api/list")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_list():
    filters = {
        "q": request.args.get("q", "").strip(),
        "supplier": request.args.get("supplier"),
        "warehouse": request.args.get("warehouse"),
        "status": request.args.get("status"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
        "total_min": request.args.get("total_min"),
        "total_max": request.args.get("total_max"),
        "has_files": request.args.get("has_files"),
    }
    return {"ok": True, "items": list_purchase_orders(filters)}


# ============================================================
#   FullView — 1) تفاصيل أمر الشراء
# ============================================================

@bp.get("/api/details/<int:order_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_details(order_id):
    details = get_purchase_order_details(order_id)

    return {
        "ok": True,
        "order": details.get("order"),
        "items": details.get("items"),
        "files": details.get("files"),
        "timeline": details.get("timeline"),
        "extra": get_purchase_order_extra(order_id),
        "stats": get_purchase_order_stats(order_id),
    }


# ============================================================
#   FullView — 2) إحصائيات أمر الشراء
# ============================================================

@bp.get("/api/stats/<int:order_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_stats(order_id):
    return {"ok": True, "stats": get_purchase_order_stats(order_id)}


# ============================================================
#   FullView — 3) المعلومات الإضافية
# ============================================================

@bp.get("/api/extra/<int:order_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_extra(order_id):
    return {"ok": True, "extra": get_purchase_order_extra(order_id)}


# ============================================================
#   FullView — 4) ملفات أمر الشراء
# ============================================================

@bp.get("/api/files/<int:order_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_files(order_id):
    return {"ok": True, "files": get_order_files(order_id)}


# ============================================================
#   FullView — 5) سجل النشاط
# ============================================================

@bp.get("/api/timeline/<int:order_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_po_timeline(order_id):
    return {"ok": True, "timeline": get_order_timeline(order_id)}



# ============================================================
#   FullView — 6) تحديث كامل للطلب (Edit Modal)
# ============================================================

@bp.post("/api/update_full/<int:id>")
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def api_update_full(id):
    data = request.get_json() or {}

    order_data = data.get("order")
    items_data = data.get("items", [])

    if not order_data:
        return {"ok": False, "error": "missing_order_data"}, 400

    # تحديث بيانات الطلب
    update_purchase_order(id, {
        "supplier_id": order_data.get("supplier_id"),
        "warehouse_id": order_data.get("warehouse_id"),
        "date": order_data.get("order_date"),
        "expected_date": order_data.get("expected_date"),
        "po_type": order_data.get("po_type"),
        "currency": order_data.get("currency"),
        "exchange_rate": order_data.get("exchange_rate"),
        "status": order_data.get("status"),
        "discount": order_data.get("discount"),
        "tax_rate": order_data.get("tax_rate"),
        "notes": order_data.get("notes"),
        "internal_notes": order_data.get("internal_notes"),
    })

    # الأصناف الموجودة
    existing_items = {str(i.id): i for i in PurchaseOrder.query.get(id).items}
    received_ids = set()

    for item in items_data:
        row_id = item.get("item_id")

        # تحديث صنف موجود
        if row_id and str(row_id) in existing_items:
            received_ids.add(str(row_id))
            update_order_item(row_id, {
                "quantity": item.get("quantity"),
                "unit_price": item.get("unit_price"),
                "discount": item.get("discount"),
                "unit": item.get("unit"),
                "tax_rate": item.get("tax_rate"),
                "description": item.get("description"),
            })

        # إضافة صنف جديد
        else:
            add_item_to_order(id, {
                "item_id": None,
                "quantity": item.get("quantity"),
                "unit_price": item.get("unit_price"),
                "discount": item.get("discount"),
                "unit": item.get("unit"),
                "tax_rate": item.get("tax_rate"),
                "description": item.get("description"),
            })

    # حذف الأصناف التي لم تعد موجودة
    for old_id, old_item in existing_items.items():
        if old_id not in received_ids:
            delete_order_item(old_item.id)

    return {"ok": True, "message": "updated"}
# ============================================================
#   3) CRUD
# ============================================================

@bp.route("/add", methods=["GET", "POST"])
@login_required
@permission_required("PURCHASE_ORDERS_ADD")
def add():
    if request.method == "POST":
        data = {
            "supplier_id": request.form.get("supplier_id"),
            "warehouse_id": request.form.get("warehouse_id"),
            "date": request.form.get("date"),
            "expected_date": request.form.get("expected_date"),
            "po_type": request.form.get("po_type"),
            "currency": request.form.get("currency"),
            "exchange_rate": request.form.get("exchange_rate"),
            "status": request.form.get("status"),
        }
        order_id = create_purchase_order(data)
        flash("تم إنشاء أمر الشراء", "success")
        return redirect(url_for("purchase_orders.edit", id=order_id))

    return render_template(
        "purchase_orders/add.html",
        suppliers=Supplier.query.all(),
        warehouses=Warehouse.query.all(),
    )


@bp.post("/api/create")
@login_required
@permission_required("PURCHASE_ORDERS_ADD")
def api_create_po():
    data = request.get_json() or {}
    if not data:
        return {"ok": False, "error": "invalid_payload"}, 400
    return {"ok": True, "id": create_purchase_order(data)}


@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def edit(id):
    order = get_purchase_order(id)
    if not order:
        flash("الطلب غير موجود", "danger")
        return redirect(url_for("purchase_orders.index"))

    if request.method == "POST":
        update_purchase_order(id, {
            "supplier_id": request.form.get("supplier_id"),
            "warehouse_id": request.form.get("warehouse_id"),
            "date": request.form.get("date"),
            "expected_date": request.form.get("expected_date"),
            "po_type": request.form.get("po_type"),
            "currency": request.form.get("currency"),
            "exchange_rate": request.form.get("exchange_rate"),
            "status": request.form.get("status"),
            "discount": request.form.get("discount"),
            "tax_rate": request.form.get("tax_rate"),
            "notes": request.form.get("notes"),
            "internal_notes": request.form.get("internal_notes"),
        })

        existing_ids = request.form.getlist("existing_item_id[]")
        item_ids = request.form.getlist("item_id[]")
        qty_list = request.form.getlist("qty[]")
        price_list = request.form.getlist("price[]")
        discount_list = request.form.getlist("item_discount[]")
        unit_list = request.form.getlist("unit[]")
        tax_rate_list = request.form.getlist("tax_rate[]")
        desc_list = request.form.getlist("description[]")

        for idx, row_id in enumerate(existing_ids):
            update_order_item(row_id, {
                "item_id": item_ids[idx],
                "quantity": qty_list[idx],
                "unit_price": price_list[idx],
                "discount": discount_list[idx],
                "unit": unit_list[idx],
                "tax_rate": tax_rate_list[idx],
                "description": desc_list[idx],
            })

        new_names = request.form.getlist("new_item_name[]")
        new_qty = request.form.getlist("new_qty[]")
        new_prices = request.form.getlist("new_unit_price[]")
        new_discounts = request.form.getlist("new_item_discount[]")
        new_units = request.form.getlist("new_unit[]")
        new_tax_rates = request.form.getlist("new_tax_rate[]")
        new_descs = request.form.getlist("new_description[]")

        for idx, name in enumerate(new_names):
            if name.strip():
                add_item_to_order(id, {
                    "item_id": None,
                    "quantity": new_qty[idx],
                    "unit_price": new_prices[idx],
                    "discount": new_discounts[idx],
                    "unit": new_units[idx],
                    "tax_rate": new_tax_rates[idx],
                    "description": new_descs[idx] or name,
                })

        flash("تم تحديث أمر الشراء", "success")
        return redirect(url_for("purchase_orders.edit", id=id))

    return render_template(
        "purchase_orders/edit.html",
        po=order,
        items=order.items,
        files=get_order_files(id),
        timeline=get_order_timeline(id),
        suppliers=Supplier.query.all(),
        warehouses=Warehouse.query.all(),
    )


@bp.get("/view/<int:id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def view(id):
    order = get_purchase_order(id)
    return render_template(
        "purchase_orders/view.html",
        po=order,
        items=order.items,
        files=get_order_files(id),
        timeline=get_order_timeline(id),
        suppliers=Supplier.query.all(),
        warehouses=Warehouse.query.all(),
    )


@bp.post("/delete/<int:id>")
@login_required
@permission_required("PURCHASE_ORDERS_DELETE")
def delete(id):
    delete_purchase_order(id)
    flash("تم حذف أمر الشراء", "success")
    return redirect(url_for("purchase_orders.index"))


# ============================================================
#   4) إدارة الأصناف داخل أمر الشراء
# ============================================================

@bp.post("/<int:order_id>/items/add")
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def add_item(order_id):
    add_item_to_order(order_id, {
        "item_id": request.form.get("item_id"),
        "quantity": request.form.get("quantity"),
        "unit_price": request.form.get("unit_price"),
        "unit": request.form.get("unit"),
        "discount": request.form.get("discount"),
        "tax_rate": request.form.get("tax_rate"),
        "description": request.form.get("description"),
    })
    flash("تم إضافة العنصر", "success")
    return redirect(url_for("purchase_orders.edit", id=order_id))


@bp.post("/<int:order_id>/items/<int:item_id>/update")
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def update_item(order_id, item_id):
    update_order_item(item_id, {
        "quantity": request.form.get("quantity"),
        "unit_price": request.form.get("unit_price"),
        "unit": request.form.get("unit"),
        "discount": request.form.get("discount"),
        "tax_rate": request.form.get("tax_rate"),
        "description": request.form.get("description"),
    })
    flash("تم تحديث العنصر", "success")
    return redirect(url_for("purchase_orders.edit", id=order_id))


@bp.post("/<int:order_id>/items/<int:item_id>/delete")
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def delete_item(order_id, item_id):
    delete_order_item(item_id)
    flash("تم حذف العنصر", "success")
    return redirect(url_for("purchase_orders.edit", id=order_id))


# ============================================================
#   5) تغيير الحالة
# ============================================================

@bp.post("/approve/<int:id>")
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def approve(id):
    approve_order(id)
    flash("تم اعتماد أمر الشراء", "success")
    return redirect(url_for("purchase_orders.edit", id=id))


@bp.post("/receive/<int:id>")
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def receive(id):
    receive_order(id)
    flash("تم استلام أمر الشراء", "success")
    return redirect(url_for("purchase_orders.edit", id=id))


@bp.post("/cancel/<int:id>")
@login_required
@permission_required("PURCHASE_ORDERS_EDIT")
def cancel(id):
    cancel_order(id)
    flash("تم إلغاء أمر الشراء", "success")
    return redirect(url_for("purchase_orders.edit", id=id))
# ============================================================
#   6) التقارير
# ============================================================

@bp.get("/report")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def report():
    filters = {
        "supplier_id": request.args.get("supplier_id"),
        "warehouse_id": request.args.get("warehouse_id"),
        "status": request.args.get("status"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
    }
    results, stats = report_purchases(filters)
    return render_template(
        "purchase_orders/report.html",
        results=results,
        stats=stats,
        suppliers=Supplier.query.all(),
        warehouses=Warehouse.query.all(),
    )


@bp.get("/report-data")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def report_data():
    filters = {
        "supplier_id": request.args.get("supplier_id"),
        "warehouse_id": request.args.get("warehouse_id"),
        "status": request.args.get("status"),
        "date_from": request.args.get("date_from"),
        "date_to": request.args.get("date_to"),
    }
    results, stats = report_purchases(filters)
    return {"ok": True, "results": results, "stats": stats}


# ============================================================
#   7) PDF — تصدير أمر شراء
# ============================================================

@bp.get("/<int:id>/export/pdf")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def export_single_po_pdf(id):
    order = get_purchase_order(id)
    if not order:
        return "Order not found", 404

    pdf = ReportPDF(
        title="تقرير أمر شراء",
        subtitle=f"رقم الطلب: {order.po_number}",
    )
    pdf.add_page()

    summary_rows = [
        ("نوع الطلب", order.po_type),
        ("الحالة", order.status),
        ("تاريخ الطلب", order.order_date.strftime("%Y-%m-%d") if order.order_date else "-"),
        ("المورد", order.supplier.name if order.supplier else "-"),
        ("المستودع", order.warehouse.name if order.warehouse else "-"),
        ("الإجمالي قبل الضريبة", order.total_amount),
        ("الضريبة", order.tax_amount),
        ("الإجمالي النهائي", order.grand_total),
        ("العملة", order.currency),
        ("سعر الصرف", order.exchange_rate),
        ("القيمة بالعملة الأساسية", order.base_amount),
    ]

    pdf.add_summary(summary_rows, datetime.now())

    headers = ["الصنف", "الوحدة", "الكمية", "السعر", "الخصم", "الضريبة", "الإجمالي"]
    rows = [
        [
            item.item.name if item.item else item.description,
            item.unit or "-",
            item.quantity,
            item.unit_price,
            item.discount,
            item.tax_amount,
            item.total_price,
        ]
        for item in order.items
    ]

    widths = pdf.auto_column_widths(headers, rows)
    pdf.add_table(headers, widths, rows)

    buffer = io.BytesIO()
    pdf.output(buffer)
    buffer.seek(0)

    return Response(
        buffer,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=purchase_order_{id}.pdf"},
    )


# ============================================================
#   8) APIs إضافية (مستودعات)
# ============================================================

@bp.get("/api/warehouse-details/<int:warehouse_id>/")
@bp.get("/api/warehouse-details/<int:warehouse_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_warehouse_details(warehouse_id):
    warehouse, pos = get_warehouse_purchase_data(warehouse_id)
    if not warehouse:
        return {"ok": False, "error": "Warehouse not found"}, 404

    return {
        "ok": True,
        "warehouse": {
            "id": warehouse.id,
            "name": warehouse.name,
            "location": warehouse.location,
        },
        "stats": {
            "po_count": len(pos),
            "last_po_number": pos[0].po_number if pos else None,
            "last_po_date": str(pos[0].created_at.date()) if pos else None,
            "total_purchases": sum([p.total_amount or 0 for p in pos]),
        },
        "purchase_orders": [
            {
                "id": p.id,
                "po_number": p.po_number,
                "supplier": p.supplier.name if p.supplier else None,
                "total": p.total_amount,
                "date": str(p.created_at.date()),
                "status": p.status,
            }
            for p in pos
        ]
    }


@bp.get("/api/warehouse-suppliers/<int:warehouse_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_warehouse_suppliers(warehouse_id):
    pos = PurchaseOrder.query.filter_by(warehouse_id=warehouse_id).order_by(PurchaseOrder.order_date.desc()).all()
    suppliers_map = {}

    for po in pos:
        s = po.supplier
        if not s:
            continue

        if s.id not in suppliers_map:
            suppliers_map[s.id] = {
                "name": s.name,
                "po_count": 0,
                "total_amount": 0,
                "last_date": None,
                "max_order": 0,
            }
        entry = suppliers_map[s.id]
        entry["po_count"] += 1
        entry["total_amount"] += po.grand_total or 0

        if not entry["last_date"] or po.order_date > entry["last_date"]:
            entry["last_date"] = po.order_date
            entry["max_order"] = po.grand_total or entry["max_order"]

    return {
        "ok": True,
        "suppliers": [
            {
                "name": v["name"],
                "po_count": v["po_count"],
                "total_amount": v["total_amount"],
                "last_date": str(v["last_date"].date()) if v["last_date"] else None,
                "max_order": v["max_order"],
            }
            for v in suppliers_map.values()
        ]
    }


@bp.get("/api/warehouse-items/<int:warehouse_id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def api_warehouse_items(warehouse_id):
    pos = PurchaseOrder.query.filter_by(warehouse_id=warehouse_id).order_by(PurchaseOrder.order_date.desc()).all()
    items_map = {}

    for po in pos:
        for it in po.items:
            item = it.item
            if not item:
                continue

            if item.id not in items_map:
                items_map[item.id] = {
                    "name": item.name,
                    "total_qty": 0,
                    "last_price": None,
                    "last_supplier": None,
                    "last_date": None,
                    "po_count": 0,
                }

            entry = items_map[item.id]
            entry["total_qty"] += it.quantity
            entry["po_count"] += 1

            if not entry["last_date"] or po.order_date > entry["last_date"]:
                entry["last_date"] = po.order_date
                entry["last_price"] = it.unit_price
                entry["last_supplier"] = po.supplier.name if po.supplier else None

    return {
        "ok": True,
        "items": [
            {
                "name": v["name"],
                "total_qty": v["total_qty"],
                "last_price": v["last_price"],
                "last_supplier": v["last_supplier"],
                "last_date": str(v["last_date"].date()) if v["last_date"] else None,
                "po_count": v["po_count"],
            }
            for v in items_map.values()
        ]
    }


# ============================================================
#   9) Modal Edit
# ============================================================

@bp.get("/modal/po/<int:id>")
@login_required
@permission_required("PURCHASE_ORDERS_VIEW")
def modal_edit_po(id):
    po = get_purchase_order(id)
    if not po:
        return "Not Found", 404

    return render_template(
        "purchase_orders/modal_edit.html",
        po=po,
        items=po.items,
        suppliers=Supplier.query.all(),
        warehouses=Warehouse.query.all(),
        files=get_order_files(id),
        timeline=get_order_timeline(id),
    )            