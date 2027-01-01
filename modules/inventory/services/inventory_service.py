from datetime import datetime
from extensions import db

from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.services.inventory_engine.costing import CostingEngine

from openpyxl import Workbook
from openpyxl.styles import Font


# ============================================================
#   تقرير المخزون — النسخة الجديدة
# ============================================================

def get_inventory_report(filters=None):
    if filters is None:
        filters = {}

    warehouse_id = filters.get("warehouse_id")
    item_id = filters.get("item_id")
    date_from = filters.get("date_from")
    date_to = filters.get("date_to")

    query = InventoryItem.query

    if warehouse_id:
        query = query.filter_by(warehouse_id=warehouse_id)

    if item_id:
        query = query.filter_by(item_id=item_id)

    inventory_items = query.all()

    report = []
    total_value = 0

    # تقييم موحّد بالتكلفة (المتوسط المتحرك، ثم سعر الشراء) — لا بسعر البيع
    for inv in inventory_items:
        item = Item.query.get(inv.item_id)
        warehouse = Warehouse.query.get(inv.warehouse_id)

        unit_cost = CostingEngine.valuation_unit_cost(inv.avg_unit_cost, item.cost_price)
        stock_value = round((inv.on_hand or 0) * unit_cost, 2)
        total_value += stock_value

        movement_query = StockMovement.query.filter_by(
            item_id=inv.item_id,
            warehouse_id=inv.warehouse_id
        )

        if date_from:
            movement_query = movement_query.filter(StockMovement.created_at >= date_from)

        if date_to:
            movement_query = movement_query.filter(StockMovement.created_at <= date_to)

        last_move = movement_query.order_by(StockMovement.created_at.desc()).first()

        report.append({
            "item_id": item.id,
            "item_name": item.name,
            "warehouse_id": warehouse.id,
            "warehouse_name": warehouse.name,
            "quantity": inv.on_hand,
            "unit_cost": round(unit_cost, 4),
            "stock_value": stock_value,
            "last_movement_date": last_move.created_at.strftime("%Y-%m-%d") if last_move else "—",
            "last_movement_type": last_move.movement_type if last_move else None,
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