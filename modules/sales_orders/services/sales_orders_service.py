from datetime import datetime
from extensions import db

from modules.sales_orders.models.sales_orders_model import (
    SalesOrder,
    SalesOrderItem,
    STATUS_DRAFT,
    STATUS_APPROVED,
    STATUS_PARTIAL,
    STATUS_SHIPPED,
    STATUS_CANCELLED,
)

from modules.customers.models.customers_model import Customer
from modules.warehouses.models.warehouses_model import Warehouse
from modules.items.models.items_model import Item

from modules.sales_orders.services.workflow_service import (
    approve_sales_order as workflow_approve_sales_order,
    cancel_sales_order as workflow_cancel_sales_order,
    ship_sales_order as workflow_ship_sales_order,
)

from modules.tenants.utils import current_tenant_id



# ============================================================
#   HELPERS — CORE UTILITIES
# ============================================================

def _order_to_list_dict(order: SalesOrder):
    customer = _customer_to_brief_dict(order.customer)
    warehouse = _warehouse_to_brief_dict(order.warehouse)

    return {
        "id": order.id,
        "status": order.status,
        "total_amount": float(order.total_amount or 0),
        "order_date": order.order_date,
        "created_at": order.created_at,
        "updated_at": order.updated_at,

        # customer
        "customer": customer,

        # warehouse
        "warehouse": warehouse,
    }


def _item_to_full_dict(item: SalesOrderItem):
    item_obj = item.item.to_dict() if item.item else {}

    shipped_qty = float(item.shipped_qty or 0)
    ordered_qty = float(item.quantity or 0)
    remaining_qty = ordered_qty - shipped_qty

    return {
        "id": item.id,
        "sales_order_id": item.sales_order_id,
        "item_id": item.item_id,
        "quantity": ordered_qty,
        "unit_price": item.unit_price,
        "total_price": item.total_price,
        "created_at": item.created_at,
        "shipped_qty": shipped_qty,
        "remaining_qty": remaining_qty,
        "item": {
            "id": item_obj.get("id"),
            "code": item_obj.get("code"),
            "name": item_obj.get("name"),
            "base_price": item_obj.get("base_price"),
            "cost_price": item_obj.get("cost_price"),
            "status": item_obj.get("status"),
        },
    }


def _customer_to_brief_dict(customer):
    if not customer:
        return None
    return {
        "id": customer.id,
        "name": customer.name,
        "company": customer.company_name or "",
        "phone": getattr(customer, "phone", None),
        "address": getattr(customer, "address", None),
        "sector": getattr(customer, "sector", None),
    }


def _warehouse_to_brief_dict(warehouse):
    if not warehouse:
        return None
    return {
        "id": warehouse.id,
        "name": warehouse.name,
        "location": getattr(warehouse, "location", None),
        "notes": getattr(warehouse, "notes", None),
        "created_at": warehouse.created_at,
    }


# ============================================================
#   TENANT FILTER HELPER
# ============================================================

def _tenant_query():
    """
    يرجّع Query مفلتر على الـ tenant الحالي.
    """
    return SalesOrder.query.filter(SalesOrder.tenant_id == current_tenant_id())


def _get_order_for_tenant_or_404(order_id):
    """
    يجلب أمر بيع مفلتر على الـ tenant الحالي أو 404.
    """
    return (
        _tenant_query()
        .filter(SalesOrder.id == order_id)
        .first_or_404()
    )


# ============================================================
#   LIST / SEARCH / BASIC GET
# ============================================================

def list_sales_orders():
    return (
        _tenant_query()
        .order_by(SalesOrder.id.desc())
        .all()
    )


def list_sales_orders_for_api():
    return [_order_to_list_dict(o) for o in list_sales_orders()]


def search_sales_orders(q=None, status=None, customer_id=None, warehouse_id=None):
    query = (
        _tenant_query()
        .join(SalesOrder.customer)
        .join(SalesOrder.warehouse)
    )

    if status:
        query = query.filter(SalesOrder.status == status)

    if customer_id:
        query = query.filter(SalesOrder.customer_id == customer_id)

    if warehouse_id:
        query = query.filter(SalesOrder.warehouse_id == warehouse_id)

    if q:
        like = f"%{q}%"
        if str(q).isdigit():
            query = query.filter(SalesOrder.id == int(q))
        else:
            query = query.filter(
                (Customer.name.ilike(like)) |
                (Warehouse.name.ilike(like))
            )

    return [
        _order_to_list_dict(o)
        for o in query.order_by(SalesOrder.id.desc()).limit(100).all()
    ]


def get_sales_order(order_id):
    return _get_order_for_tenant_or_404(order_id)


# ============================================================
#   FULL VIEW
# ============================================================

def get_sales_order_full(order_id):
    order = _get_order_for_tenant_or_404(order_id)

    customer = _customer_to_brief_dict(order.customer)
    warehouse = _warehouse_to_brief_dict(order.warehouse)
    items = [_item_to_full_dict(it) for it in order.items]

    # ============================
    # DELIVERY LINES
    # ============================
    delivery_lines = []
    for sh in order.shipments:
        for ln in sh.lines:
            delivery_lines.append({
                "id": ln.id,
                "item_id": ln.item_id,
                "quantity": ln.quantity,
                "created_at": ln.created_at,
                "item_name": ln.item.name if ln.item else None,
            })

    # ============================
    # TOTALS
    # ============================
    ordered_sum = sum(float(it.quantity or 0) for it in order.items)
    shipped_sum = sum(float(it.shipped_qty or 0) for it in order.items)
    remaining_to_ship = ordered_sum - shipped_sum

    totals = {
        "total_amount": float(order.total_amount or 0),
        "items_count": len(order.items),
        "ordered_sum": ordered_sum,
        "shipped_sum": shipped_sum,
        "remaining_to_ship": remaining_to_ship,
    }

    # ============================
    # DELIVERY OBJECT
    # ============================
    delivery = {
        "shipments": [
            {
                "created_at": dl["created_at"],
                "item_name": dl["item_name"],
                "qty": dl["quantity"],
                "user": None,
            }
            for dl in delivery_lines
        ],
        "total_shipped": shipped_sum,
        "total_ordered": ordered_sum,
    }

    # ============================
    # DETAILS (للتوافق مع FullView)
    # ============================
    details = {
        "order": {
            "id": order.id,
            "status": order.status,
            "status_sub": order.status_sub,
            "approval_status": order.approval_status,
            "customer_id": order.customer_id,
            "warehouse_id": order.warehouse_id,
            "order_date": order.order_date,
            "notes": order.notes,
            "total_amount": float(order.total_amount or 0),
            "remaining_to_ship": remaining_to_ship,
        },
        "items": items,
        "delivery_lines": delivery_lines,
    }

    # ============================================================
    # WORKFLOW + APPROVAL CHAIN  ← الجزء الذي كان مفقودًا
    # ============================================================
    from modules.sales_orders.services.approval_chain_service import get_approval_chain

    workflow = {
        "status": order.status,
        "status_sub": order.status_sub,
        "approval_status": order.approval_status,
        "submitted_at": order.submitted_at,
        "approved_at": order.approved_at,
        "rejected_at": order.rejected_at,
        "closed_at": order.closed_at,
        "reopened_at": order.reopened_at,
        "rejection_reason": order.rejection_reason,
        "close_reason": order.close_reason,
    }

    chain = get_approval_chain(order_id)
    workflow["approval_chain"] = [
        {
            "id": s.id,
            "step_number": s.step_number,
            "role_required": s.role_required,
            "status": s.status,
            "skipped": s.skipped,
            "user_id": s.user_id,
            "approved_at": s.approved_at,
            "comment": s.comment,
        }
        for s in chain
    ]
    
    details["workflow"] = workflow
    # ============================
    # FINAL RESPONSE
    # ============================
    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "warehouse_id": order.warehouse_id,
        "status": order.status,
        "order_date": order.order_date,
        "notes": order.notes,
        "total_amount": float(order.total_amount or 0),
        "created_at": order.created_at,
        "updated_at": order.updated_at,
        "customer": customer,
        "warehouse": warehouse,
        "items": items,
        "totals": totals,
        "delivery": delivery,
        "details": details,
        "workflow": workflow,   # ← السطر السحري
    }


# ============================================================
#   CREATE / UPDATE (ORDER + ITEMS)
# ============================================================

def _extract_order_payload(data):
    """
    يدعم الشكلين:
    1) { order:{...}, items:[...] }
    2) { customer_id:..., warehouse_id:..., items:[...] }
    """
    if "order" in data:
        return data.get("order") or {}, data.get("items") or []
    return data, data.get("items") or []


def create_sales_order(data):
    order_data, items_data = _extract_order_payload(data)

    date_str = order_data.get("order_date")
    order_date = datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.utcnow()

    order = SalesOrder(
        customer_id=order_data.get("customer_id"),
        warehouse_id=order_data.get("warehouse_id"),
        notes=order_data.get("notes"),
        status=STATUS_DRAFT,
        total_amount=0,
        order_date=order_date,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    # 🔥 أهم سطر — هذا اللي كان ناقص
    from flask_login import current_user
    order.created_by_id = current_user.id

    # 🔥 ربط الطلب بالـ tenant الحالي
    order.tenant_id = current_tenant_id()

    db.session.add(order)
    db.session.flush()

    for row in items_data:
        quantity = float(row.get("quantity") or 0)
        unit_price = float(row.get("unit_price") or 0)

        db.session.add(SalesOrderItem(
            sales_order_id=order.id,
            item_id=row.get("item_id"),
            quantity=quantity,
            unit_price=unit_price,
            total_price=quantity * unit_price,
        ))

    db.session.commit()
    recalc_total(order.id)

    return order.id


def update_sales_order(order_id, data):
    order = _get_order_for_tenant_or_404(order_id)

    if order.status in [STATUS_SHIPPED, STATUS_CANCELLED]:
        return False

    order_data, items_data = _extract_order_payload(data)

    order.customer_id = order_data.get("customer_id", order.customer_id)
    order.warehouse_id = order_data.get("warehouse_id", order.warehouse_id)
    order.notes = order_data.get("notes", order.notes)

    date_val = order_data.get("order_date")
    if date_val:
        try:
            order.order_date = datetime.strptime(date_val, "%Y-%m-%d")
        except Exception:
            pass

    order.updated_at = datetime.utcnow()

    # تحديث الأصناف بدون حذف shipped_qty
    existing_items = {it.item_id: it for it in order.items}
    new_items = {row["item_id"]: row for row in items_data}

    # تحديث الموجود
    for item_id, row in new_items.items():
        if item_id in existing_items:
            it = existing_items[item_id]
            it.quantity = float(row.get("quantity") or it.quantity)
            it.unit_price = float(row.get("unit_price") or it.unit_price)
            it.total_price = it.quantity * it.unit_price
        else:
            db.session.add(SalesOrderItem(
                sales_order_id=order.id,
                item_id=item_id,
                quantity=float(row.get("quantity") or 0),
                unit_price=float(row.get("unit_price") or 0),
                total_price=float(row.get("quantity") or 0) * float(row.get("unit_price") or 0),
            ))

    # حذف الأصناف التي لم تعد موجودة
    for item_id, it in existing_items.items():
        if item_id not in new_items:
            if float(it.shipped_qty or 0) > 0:
                return False  # لا يمكن حذف صنف تم شحنه
            db.session.delete(it)

    db.session.commit()
    recalc_total(order.id)
    return True


# ============================================================
#   DELETE SALES ORDER (SQLite Safe)
# ============================================================

def delete_sales_order(order_id):
    from extensions import db

    # الموديلات الأساسية
    from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem
    from modules.sales_orders.models.sales_order_timeline import SalesOrderTimeline
    from modules.sales_orders.models.sales_order_file import SalesOrderFile
    from modules.sales_orders.models.sales_order_approval_model import SalesOrderApproval

    # الشحنات
    from modules.shipments.models.shipments_model import ShipmentHeader, ShipmentLine

    order = _get_order_for_tenant_or_404(order_id)

    # لا يمكن حذف طلب مشحون أو ملغي
    if order.status in [STATUS_SHIPPED, STATUS_CANCELLED]:
        return False

    # ------------------------------------------------------------
    # حذف السطور
    # ------------------------------------------------------------
    SalesOrderItem.query.filter_by(sales_order_id=order_id).delete(synchronize_session=False)

    # ------------------------------------------------------------
    # حذف الـ timeline
    # ------------------------------------------------------------
    SalesOrderTimeline.query.filter_by(sales_order_id=order_id).delete(synchronize_session=False)

    # ------------------------------------------------------------
    # حذف الملفات
    # ------------------------------------------------------------
    SalesOrderFile.query.filter_by(sales_order_id=order_id).delete(synchronize_session=False)

    # ------------------------------------------------------------
    # حذف سلسلة الاعتماد
    # ------------------------------------------------------------
    SalesOrderApproval.query.filter_by(sales_order_id=order_id).delete(synchronize_session=False)

    # ------------------------------------------------------------
    # حذف الشحنات المرتبطة
    # ------------------------------------------------------------
    shipment_headers = ShipmentHeader.query.filter_by(sales_order_id=order_id).all()
    shipment_ids = [s.id for s in shipment_headers]

    if shipment_ids:
        ShipmentLine.query.filter(ShipmentLine.header_id.in_(shipment_ids)).delete(synchronize_session=False)
        ShipmentHeader.query.filter(ShipmentHeader.id.in_(shipment_ids)).delete(synchronize_session=False)

    # ------------------------------------------------------------
    # حذف الطلب نفسه
    # ------------------------------------------------------------
    SalesOrder.query.filter_by(id=order_id).delete(synchronize_session=False)

    db.session.commit()
    return True


# ============================================================
#   ITEMS (PER ORDER)
# ============================================================

def recalc_total(order_id):
    order = _get_order_for_tenant_or_404(order_id)
    order.total_amount = sum(float(item.total_price or 0) for item in order.items)
    order.updated_at = datetime.utcnow()
    db.session.commit()


def add_item_to_order(order_id, data):
    order = _get_order_for_tenant_or_404(order_id)

    if order.status != STATUS_DRAFT:
        return False

    quantity = float(data.get("quantity") or 0)
    unit_price = float(data.get("unit_price") or 0)

    db.session.add(SalesOrderItem(
        sales_order_id=order.id,
        item_id=data.get("item_id"),
        quantity=quantity,
        unit_price=unit_price,
        total_price=quantity * unit_price,
    ))

    db.session.commit()
    recalc_total(order.id)
    return True


def update_order_item(item_id, data):
    item = SalesOrderItem.query.get_or_404(item_id)
    order = item.sales_order

    # تأكيد أن الطلب ضمن الـ tenant الحالي
    if order.tenant_id != current_tenant_id():
        return False

    if order.status != STATUS_DRAFT:
        return False

    quantity = float(data.get("quantity") or 0)
    unit_price = float(data.get("unit_price") or 0)

    item.quantity = quantity
    item.unit_price = unit_price
    item.total_price = quantity * unit_price

    db.session.commit()
    recalc_total(order.id)
    return True


def delete_order_item(item_id):
    item = SalesOrderItem.query.get_or_404(item_id)
    order = item.sales_order

    # تأكيد أن الطلب ضمن الـ tenant الحالي
    if order.tenant_id != current_tenant_id():
        return False

    if order.status != STATUS_DRAFT:
        return False

    if float(item.shipped_qty or 0) > 0:
        return False

    db.session.delete(item)
    db.session.commit()
    recalc_total(order.id)
    return True


# ============================================================
#   WORKFLOW — DELEGATION TO workflow_service
# ============================================================

def change_status(order_id, new_status):
    order = _get_order_for_tenant_or_404(order_id)
    order.status = new_status
    order.updated_at = datetime.utcnow()
    db.session.commit()
    return True


def approve_order(order_id):
    # التأكد أن الطلب ضمن الـ tenant الحالي
    _get_order_for_tenant_or_404(order_id)
    return bool(workflow_approve_sales_order(order_id).get("ok"))


def cancel_order(order_id):
    _get_order_for_tenant_or_404(order_id)
    return bool(workflow_cancel_sales_order(order_id).get("ok"))


def deliver_order(order_id):
    _get_order_for_tenant_or_404(order_id)
    return bool(workflow_ship_sales_order(order_id, shipment_lines=None))


def deliver_partial_order(order_id, shipment_lines):
    _get_order_for_tenant_or_404(order_id)
    result = workflow_ship_sales_order(order_id, shipment_lines=shipment_lines)
    return result

# ============================================================
#   REPORTS
# ============================================================

def report_sales(filters=None):
    query = _tenant_query()

    if filters:
        if filters.get("customer_id"):
            query = query.filter_by(customer_id=filters["customer_id"])

        if filters.get("warehouse_id"):
            query = query.filter_by(warehouse_id=filters["warehouse_id"])

        if filters.get("date_from"):
            df = datetime.strptime(filters["date_from"], "%Y-%m-%d")
            query = query.filter(SalesOrder.order_date >= df)

        if filters.get("date_to"):
            dt = datetime.strptime(filters["date_to"], "%Y-%m-%d")
            query = query.filter(SalesOrder.order_date <= dt)

    # المرحلة 6: تحميل العميل والمستودع مسبقًا بدل استعلامين لكل أمر (N+1)
    from sqlalchemy.orm import joinedload

    orders = (
        query.options(joinedload(SalesOrder.customer), joinedload(SalesOrder.warehouse))
        .order_by(SalesOrder.order_date.desc(), SalesOrder.id.desc())
        .all()
    )

    report = []
    total_amount = 0

    for o in orders:
        total_amount += float(o.total_amount or 0)

        report.append({
            "id": o.id,
            "customer_name": o.customer.name if o.customer else "",
            "warehouse_name": o.warehouse.name if o.warehouse else "",
            "status": o.status,
            "total_amount": float(o.total_amount or 0),
            "order_date": o.order_date,
        })

    return report, total_amount


def export_sales_to_excel(filters=None):
    """المرحلة 6: مصنف Excel عربي RTL بالترميز الموحّد (بدل رؤوس إنجليزية)."""
    from modules.reports.services.excel_export import build_document_workbook

    report, total = report_sales(filters)
    meta = []
    for key, label in (("customer_id", "معرف العميل"), ("warehouse_id", "معرف المستودع"), ("date_from", "من تاريخ"), ("date_to", "إلى تاريخ")):
        if (filters or {}).get(key):
            meta.append([label, filters[key]])
    meta.append(["عدد الطلبات", len(report)])

    headers = ["رقم الأمر", "العميل", "المستودع", "الحالة", "الإجمالي", "التاريخ"]
    rows = [
        [r["id"], r.get("customer_name") or "—", r.get("warehouse_name") or "—", r.get("status") or "",
         float(r.get("total_amount") or 0), r["order_date"].strftime("%Y-%m-%d") if r.get("order_date") else ""]
        for r in report
    ]
    return build_document_workbook("تقرير المبيعات", meta_rows=meta, headers=headers, rows=rows,
                                  totals=[["إجمالي المبيعات", round(float(total or 0), 2)]], sheet_title="Sales Report")


# ============================================================
#   API COMPATIBILITY ALIASES
# ============================================================

add_sales_order_item = add_item_to_order
update_sales_order_item = update_order_item
delete_sales_order_item = delete_order_item

approve_sales_order = approve_order
cancel_sales_order = cancel_order


# ============================================================
#   تصدير أمر بيع مفرد إلى Excel (المرحلة 6)
# ============================================================

def export_sales_order_excel(order_id):
    """مصنف Excel لأمر بيع واحد (كان الزر يفتح ملف JS ثابتًا غير موجود)."""
    from modules.reports.services.excel_export import build_document_workbook

    order = _get_order_for_tenant_or_404(order_id)
    items = order.items or []

    meta = [
        ["رقم الأمر", order.id],
        ["العميل", order.customer.name if order.customer else "—"],
        ["المستودع", order.warehouse.name if order.warehouse else "—"],
        ["تاريخ الأمر", order.order_date.strftime("%Y-%m-%d") if order.order_date else "—"],
        ["الحالة", order.status or ""],
    ]
    headers = ["#", "الصنف", "الكود", "الوحدة", "الكمية", "سعر الوحدة", "الإجمالي"]
    rows = []
    for idx, it in enumerate(items, start=1):
        item = it.item
        rows.append([
            idx,
            item.name if item else f"صنف #{it.item_id}",
            (item.code if item and item.code else "—"),
            (item.base_unit if item and getattr(item, "base_unit", None) else "—"),
            float(it.quantity or 0),
            float(it.unit_price or 0),
            float(it.total_price or 0),
        ])

    totals = [["المجموع قبل الضريبة", round(float(order.total_amount or 0), 2)]]
    if getattr(order, "tax_amount", None):
        totals.append(["الضريبة", round(float(order.tax_amount or 0), 2)])
    totals.append(["الإجمالي", round(float(getattr(order, "grand_total", None) or order.total_amount or 0), 2)])

    if order.notes:
        meta.append(["ملاحظات", order.notes])

    return build_document_workbook("أمر بيع", meta_rows=meta, headers=headers, rows=rows, totals=totals,
                                  sheet_title="Sales Order")
