from extensions import db
from models.items import Item
from models.warehouses import Warehouse
from models.stock_movement import StockMovement
from models.inventory import InventoryItem

from openpyxl import Workbook
from openpyxl.styles import Font
from datetime import datetime


# ============================================================
#   تقرير المخزون — Enterprise Level
# ============================================================

def get_inventory_report(filters=None):

    warehouse_id = filters.get("warehouse_id")
    item_id = filters.get("item_id")
    date_from = filters.get("date_from")
    date_to = filters.get("date_to")

    # 1) جلب كل عناصر المخزون
    query = InventoryItem.query

    if warehouse_id:
        query = query.filter_by(warehouse_id=warehouse_id)

    if item_id:
        query = query.filter_by(item_id=item_id)

    inventory_items = query.all()

    report = []
    total_value = 0

    for inv in inventory_items:

        item = inv.item
        warehouse = inv.warehouse

        # 2) حساب قيمة المخزون
        stock_value = inv.quantity * item.base_price
        total_value += stock_value

        # 3) جلب آخر حركة مخزون
        last_move = (
            StockMovement.query
            .filter_by(item_id=item.id, warehouse_id=warehouse.id)
            .order_by(StockMovement.created_at.desc())
            .first()
        )

        last_movement_date = (
            last_move.created_at.strftime("%Y-%m-%d")
            if last_move else "—"
        )

        last_movement_type = last_move.movement_type if last_move else None

        # 4) إضافة الصف
        report.append({
            "item_id": item.id,
            "item_name": item.name,
            "warehouse_id": warehouse.id,
            "warehouse_name": warehouse.name,
            "quantity": inv.quantity,
            "stock_value": stock_value,
            "last_movement_date": last_movement_date,
            "last_movement_type": last_movement_type,
        })

    return report, total_value


# ============================================================
#   تصدير CSV
# ============================================================

def export_inventory_csv(filters=None):
    report, total_value = get_inventory_report(filters)

    lines = []
    lines.append("Item,Warehouse,Quantity,Value,Last Movement,Type\n")

    for r in report:
        row = f"{r['item_name']},{r['warehouse_name']},{r['quantity']},{r['stock_value']},{r['last_movement_date']},{r['last_movement_type']}\n"
        lines.append(row)

    lines.append(f"\nTOTAL VALUE,,,{total_value},,\n")

    return "".join(lines)


# ============================================================
#   تصدير Excel
# ============================================================

def export_inventory_excel(filters=None):
    report, total_value = get_inventory_report(filters)

    wb = Workbook()
    ws = wb.active
    ws.title = "Inventory Report"

    headers = ["Item", "Warehouse", "Quantity", "Value", "Last Movement", "Type"]
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True)

    for r in report:
        ws.append([
            r["item_name"],
            r["warehouse_name"],
            r["quantity"],
            r["stock_value"],
            r["last_movement_date"],
            r["last_movement_type"],
        ])

    ws.append(["", "", "", "TOTAL", total_value, ""])

    return wb