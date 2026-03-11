from datetime import datetime
from extensions import db

from models.sales_orders import (
    SalesOrder,
    SalesOrderItem,
    STATUS_DRAFT,
    STATUS_CONFIRMED,
    STATUS_DELIVERED,
    STATUS_CANCELLED,
)

from services.financial_transactions import add_transaction
from services.inventory_coordinator import InventoryCoordinator

from openpyxl import Workbook
from openpyxl.styles import Font


# ============================================================
#   قائمة أوامر البيع
# ============================================================

def list_sales_orders():
    return SalesOrder.query.order_by(SalesOrder.id.desc()).all()


def get_sales_order(order_id):
    return SalesOrder.query.get_or_404(order_id)


# ============================================================
#   إنشاء أمر بيع
# ============================================================

def create_sales_order(data):

    order = SalesOrder(
        customer_id=data.get("customer_id"),
        warehouse_id=data.get("warehouse_id"),
        notes=data.get("notes"),
        status=STATUS_DRAFT,
        total_amount=0,
        order_date=datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.session.add(order)
    db.session.commit()

    return order.id


# ============================================================
#   تعديل أمر بيع
# ============================================================

def update_sales_order(order_id, data):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status in [STATUS_DELIVERED, STATUS_CONFIRMED]:
        return False

    order.customer_id = data.get("customer_id")
    order.warehouse_id = data.get("warehouse_id")
    order.notes = data.get("notes")
    order.updated_at = datetime.utcnow()

    db.session.commit()
    return True


# ============================================================
#   حذف أمر بيع
# ============================================================

def delete_sales_order(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status in [STATUS_DELIVERED, STATUS_CONFIRMED]:
        return False

    db.session.delete(order)
    db.session.commit()
    return True


# ============================================================
#   عناصر أمر البيع
# ============================================================

def recalc_total(order_id):
    order = SalesOrder.query.get_or_404(order_id)
    order.total_amount = sum(item.total_price for item in order.items)
    order.updated_at = datetime.utcnow()
    db.session.commit()


def add_item_to_order(order_id, data):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status in [STATUS_DELIVERED, STATUS_CONFIRMED]:
        return False

    quantity = float(data.get("quantity") or 0)
    unit_price = float(data.get("unit_price") or 0)

    item = SalesOrderItem(
        sales_order_id=order_id,
        item_id=data.get("item_id"),
        quantity=quantity,
        unit_price=unit_price,
        total_price=quantity * unit_price,
    )

    db.session.add(item)
    db.session.commit()
    recalc_total(order_id)
    return True


def update_order_item(item_id, data):
    item = SalesOrderItem.query.get_or_404(item_id)
    order = item.sales_order

    if order.status in [STATUS_DELIVERED, STATUS_CONFIRMED]:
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

    if order.status in [STATUS_DELIVERED, STATUS_CONFIRMED]:
        return False

    db.session.delete(item)
    db.session.commit()
    recalc_total(order.id)
    return True


# ============================================================
#   إدارة الحالات
# ============================================================

def change_status(order_id, new_status):
    order = SalesOrder.query.get_or_404(order_id)
    order.status = new_status
    order.updated_at = datetime.utcnow()
    db.session.commit()
    return True


def confirm_order(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status != STATUS_DRAFT:
        return False

    inv = InventoryCoordinator()

    # تحقق من توفر المخزون
    ok, message = inv.check_order_items(order)
    if not ok:
        return False

    # حجز الكميات
    res = inv.reserve_order(order)
    if not res.ok:
        return False

    return change_status(order_id, STATUS_CONFIRMED)


def deliver_order(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status != STATUS_CONFIRMED:
        return False

    if len(order.items) == 0:
        return False

    inv = InventoryCoordinator()

    # تحويل الحجز إلى خروج فعلي
    ok = inv.commit_shipment(order)
    if not ok:
        return False

    change_status(order_id, STATUS_DELIVERED)

    # تحديث المجموع قبل التسجيل المالي
    recalc_total(order_id)

    # تسجيل العملية المالية
    add_transaction(
        operation_type="بيع",
        amount=order.total_amount,
        reference_type="أمر بيع",
        reference_id=order.id,
        note=f"تسليم أمر بيع رقم {order.id}"
    )

    return True


def cancel_order(order_id):
    order = SalesOrder.query.get_or_404(order_id)

    if order.status == STATUS_DELIVERED:
        return False

    # لو كان الطلب مؤكد، نفك الحجز
    if order.status == STATUS_CONFIRMED:
        inv = InventoryCoordinator()
        inv.unreserve_order(order)

    return change_status(order_id, STATUS_CANCELLED)


# ============================================================
#   تقرير المبيعات
# ============================================================

def report_sales(filters=None):
    query = SalesOrder.query

    if filters:
        if filters.get("customer_id"):
            query = query.filter_by(customer_id=filters["customer_id"])

        if filters.get("warehouse_id"):
            query = query.filter_by(warehouse_id=filters["warehouse_id"])

        if filters.get("date_from"):
            query = query.filter(SalesOrder.order_date >= filters["date_from"])

        if filters.get("date_to"):
            query = query.filter(SalesOrder.order_date <= filters["date_to"])

    orders = query.order_by(SalesOrder.order_date.desc()).all()

    report = []
    total_amount = 0

    for o in orders:
        total_amount += o.total_amount

        report.append({
            "id": o.id,
            "customer_name": o.customer.name,
            "warehouse_name": o.warehouse.name,
            "status": o.status,
            "total_amount": o.total_amount,
            "order_date": o.order_date,
        })

    return report, total_amount


def export_sales_to_csv(filters=None):
    report, total = report_sales(filters)

    lines = []
    lines.append("ID,Customer,Warehouse,Status,Total,Date\n")

    for r in report:
        row = f"{r['id']},{r['customer_name']},{r['warehouse_name']},{r['status']},{r['total_amount']},{r['order_date']}\n"
        lines.append(row)

    lines.append(f"\nTOTAL SALES,,,{total},,\n")

    return "".join(lines)


def export_sales_to_excel(filters=None):
    report, total = report_sales(filters)

    wb = Workbook()
    ws = wb.active
    ws.title = "Sales Report"

    headers = ["ID", "Customer", "Warehouse", "Status", "Total", "Date"]
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True)

    for r in report:
        ws.append([
            r["id"],
            r["customer_name"],
            r["warehouse_name"],
            r["status"],
            r["total_amount"],
            r["order_date"],
        ])

    ws.append(["", "", "", "TOTAL", total, ""])

    return wb