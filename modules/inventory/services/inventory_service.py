from datetime import datetime
from extensions import db

from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.services.inventory_engine.costing import CostingEngine


# ============================================================
#   تقرير المخزون — النسخة الجديدة
# ============================================================

def _report_tenant_id():
    """مستأجر التقرير من سياق الجلسة (دفاع إضافي فوق فلتر العزل العام)."""
    try:
        from flask import g
        from flask_login import current_user

        tid = getattr(g, "current_tenant_id", None)
        if tid is None and current_user.is_authenticated and not current_user.is_system_owner:
            tid = getattr(current_user, "tenant_id", None)
        return int(tid) if tid is not None else None
    except Exception:
        return None


def get_inventory_report(filters=None):
    """تقرير الأرصدة بالتكلفة — استعلام واحد للأرصدة (مع الصنف والمستودع) واستعلام
    واحد لآخر حركة لكل (صنف، مستودع) بدل 3 استعلامات لكل صف (المرحلة 6)."""
    from sqlalchemy import func

    if filters is None:
        filters = {}

    warehouse_id = filters.get("warehouse_id")
    item_id = filters.get("item_id")
    date_from = filters.get("date_from")
    date_to = filters.get("date_to")

    from sqlalchemy.orm import joinedload

    query = InventoryItem.query.options(joinedload(InventoryItem.item), joinedload(InventoryItem.warehouse))
    tenant_id = _report_tenant_id()
    if tenant_id is not None:
        query = query.filter(InventoryItem.tenant_id == tenant_id)
    if warehouse_id:
        query = query.filter(InventoryItem.warehouse_id == warehouse_id)
    if item_id:
        query = query.filter(InventoryItem.item_id == item_id)
    inventory_items = query.order_by(InventoryItem.item_id, InventoryItem.warehouse_id).all()

    # آخر حركة لكل (صنف، مستودع) في استعلام واحد بدل استعلام لكل صف
    last_moves = {}
    if inventory_items:
        movement_query = StockMovement.query.filter(StockMovement.tenant_id == tenant_id) if tenant_id is not None \
            else StockMovement.query
        if warehouse_id:
            movement_query = movement_query.filter(StockMovement.warehouse_id == warehouse_id)
        if item_id:
            movement_query = movement_query.filter(StockMovement.item_id == item_id)
        if date_from:
            movement_query = movement_query.filter(StockMovement.created_at >= date_from)
        if date_to:
            movement_query = movement_query.filter(StockMovement.created_at <= date_to)
        ranked = movement_query.with_entities(
            StockMovement.item_id.label("item_id"),
            StockMovement.warehouse_id.label("warehouse_id"),
            StockMovement.created_at.label("last_at"),
            StockMovement.movement_type.label("movement_type"),
            func.row_number().over(
                partition_by=(StockMovement.item_id, StockMovement.warehouse_id),
                order_by=(StockMovement.created_at.desc(), StockMovement.id.desc()),
            ).label("rn"),
        ).subquery()
        from sqlalchemy import select

        for r in db.session.execute(select(ranked).where(ranked.c.rn == 1)).all():
            last_moves[(r.item_id, r.warehouse_id)] = r

    report = []
    total_value = 0

    # تقييم موحّد بالتكلفة (المتوسط المتحرك، ثم سعر الشراء) — لا بسعر البيع
    for inv in inventory_items:
        item = inv.item
        warehouse = inv.warehouse
        if item is None:
            continue

        unit_cost = CostingEngine.valuation_unit_cost(inv.avg_unit_cost, item.cost_price)
        stock_value = round((inv.on_hand or 0) * unit_cost, 2)
        total_value += stock_value

        last_move = last_moves.get((inv.item_id, inv.warehouse_id))
        report.append({
            "item_id": item.id,
            "item_code": item.code or "",
            "item_name": item.name,
            "warehouse_id": warehouse.id if warehouse else inv.warehouse_id,
            "warehouse_name": warehouse.name if warehouse else "—",
            "quantity": inv.on_hand,
            "unit_cost": round(unit_cost, 4),
            "stock_value": stock_value,
            "last_movement_date": last_move.last_at.strftime("%Y-%m-%d") if last_move and last_move.last_at else "—",
            "last_movement_type": last_move.movement_type if last_move else None,
        })

    return report, total_value


# ============================================================
#   تصدير CSV (المرحلة 6: اقتباس صحيح للحقول + ترميز عربي مفهوم في Excel)
# ============================================================

INVENTORY_EXPORT_COLUMNS = (
    ("item_code", "الرمز"),
    ("item_name", "الصنف"),
    ("warehouse_name", "المستودع"),
    ("quantity", "الرصيد"),
    ("unit_cost", "متوسط التكلفة"),
    ("stock_value", "قيمة المخزون"),
    ("last_movement_date", "آخر حركة"),
    ("last_movement_type", "نوع الحركة"),
)


def export_inventory_csv(filters=None):
    """يُرجع نص CSV مفصولًا بفواصل مع اقتباس الحقول (كان يُبنى بدمج نصي بلا اقتباس،
    فأي اسم صناف يحتوي فاصلة يكسر الأعمدة) وبترويسة BOM ليقرأ Excel العربية."""
    import csv
    import io

    report, total_value = get_inventory_report(filters)

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([label for _, label in INVENTORY_EXPORT_COLUMNS])
    for r in report:
        writer.writerow([r.get(key, "") for key, _ in INVENTORY_EXPORT_COLUMNS])
    writer.writerow([])
    writer.writerow(["الإجمالي", "", "", "", "", round(total_value, 2), "", ""])

    return "\ufeff" + buffer.getvalue()


# ============================================================
#   تصدير Excel
# ============================================================

def export_inventory_excel(filters=None):
    """مصنف Excel عربي RTL بالترميز الموحّد (openpyxl)."""
    from modules.reports.services.excel_export import build_document_workbook

    report, total_value = get_inventory_report(filters)

    rows = [[r.get(key, "") for key, _ in INVENTORY_EXPORT_COLUMNS] for r in report]
    for row in rows:
        for index in (3, 4, 5):
            row[index] = float(row[index] or 0)

    return build_document_workbook(
        "تقرير الأرصدة بالتكلفة",
        meta_rows=[["عدد الأرصدة", len(report)], ["طريقة التقييم", "متوسط التكلفة المتحرك"]],
        headers=[label for _, label in INVENTORY_EXPORT_COLUMNS],
        rows=rows,
        totals=[["إجمالي قيمة المخزون", round(total_value, 2)]],
        sheet_title="Inventory Report",
    )
