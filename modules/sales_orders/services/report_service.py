from datetime import datetime
from extensions import db

from modules.sales_orders.models.sales_orders_model import SalesOrder
from openpyxl import Workbook
from openpyxl.styles import Font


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
            df = datetime.strptime(filters["date_from"], "%Y-%m-%d")
            query = query.filter(SalesOrder.order_date >= df)

        if filters.get("date_to"):
            dt = datetime.strptime(filters["date_to"], "%Y-%m-%d")
            query = query.filter(SalesOrder.order_date <= dt)

    orders = query.order_by(SalesOrder.order_date.desc()).all()

    report = []
    total_amount = 0.0

    for o in orders:
        total_amount += float(o.total_amount or 0)

        report.append({
            "id": o.id,
            "customer_name": o.customer.name if o.customer else None,
            "warehouse_name": o.warehouse.name if o.warehouse else None,
            "status": o.status,
            "total_amount": float(o.total_amount or 0),
            "order_date": o.order_date,
        })

    return report, total_amount


# ============================================================
#   تصدير Excel
# ============================================================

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
            float(r["total_amount"] or 0),
            r["order_date"].strftime("%Y-%m-%d") if r["order_date"] else "",
        ])

    ws.append(["", "", "", "TOTAL", total, ""])

    return wb