from datetime import datetime
from extensions import db

# ✔ StockMovement من ملفه الصحيح
from models.stock_movement import StockMovement

# ✔ StockTransfer من ملفه الصحيح
from models.stock_transfer import StockTransfer

from models.inventory import InventoryItem


# =====================================================
# Helper: تحديث المخزون
# =====================================================
def _apply_stock_movement(movement: StockMovement):
    record = InventoryItem.query.filter_by(
        item_id=movement.item_id,
        warehouse_id=movement.warehouse_id
    ).first()

    if not record:
        record = InventoryItem(
            item_id=movement.item_id,
            warehouse_id=movement.warehouse_id,
            quantity=0,
            min_quantity=0
        )
        db.session.add(record)

    if movement.movement_type == "IN":
        record.quantity += movement.quantity
    elif movement.movement_type == "OUT":
        record.quantity -= movement.quantity

    record.updated_at = datetime.utcnow()


# =====================================================
# ORM versions (للاستخدام داخل صفحات HTML)
# =====================================================
def orm_movements():
    return StockMovement.query.order_by(StockMovement.created_at.desc()).all()


def orm_transfers():
    return StockTransfer.query.order_by(StockTransfer.created_at.desc()).all()


# =====================================================
# JSON API versions (ترجع بيانات خام فقط)
# =====================================================
def list_stock_movements():
    movements = orm_movements()
    return [
        {
            "id": m.id,
            "item_id": m.item_id,
            "warehouse_id": m.warehouse_id,
            "supplier_id": m.supplier_id,
            "movement_type": m.movement_type,
            "quantity": m.quantity,
            "note": m.note,
            "created_at": m.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for m in movements
    ]


def list_stock_transfers():
    transfers = orm_transfers()
    return [
        {
            "id": t.id,
            "item_id": t.item_id,
            "from_warehouse_id": t.from_warehouse_id,
            "to_warehouse_id": t.to_warehouse_id,
            "quantity": t.quantity,
            "note": t.note,
            "created_at": t.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for t in transfers
    ]


# =====================================================
# إنشاء حركة مخزون
# =====================================================
def create_stock_movement(data):
    item_id = data.get("item_id")
    warehouse_id = data.get("warehouse_id")
    supplier_id = data.get("supplier_id")
    movement_type = data.get("movement_type")
    quantity = float(data.get("quantity", 0))
    note = data.get("note", "")

    if not item_id or not warehouse_id or movement_type not in ["IN", "OUT"]:
        raise ValueError("invalid_data")

    movement = StockMovement(
        item_id=item_id,
        warehouse_id=warehouse_id,
        supplier_id=supplier_id,
        movement_type=movement_type,
        quantity=quantity,
        note=note,
    )
    db.session.add(movement)

    _apply_stock_movement(movement)

    db.session.commit()

    return movement.id


# =====================================================
# إنشاء تحويل مخزون (مع منع التحويل من مستودع فارغ)
# =====================================================
def create_stock_transfer(data):
    item_id = data.get("item_id")
    from_warehouse_id = data.get("from_warehouse_id")
    to_warehouse_id = data.get("to_warehouse_id")
    quantity = float(data.get("quantity", 0))
    note = data.get("note", "")

    # تحقق أساسي من البيانات
    if not item_id or not from_warehouse_id or not to_warehouse_id or quantity <= 0:
        raise ValueError("invalid_data")

    # ممنوع التحويل لنفس المستودع
    if str(from_warehouse_id) == str(to_warehouse_id):
        raise ValueError("same_warehouse")

    # تحقق من الكمية المتاحة في المستودع المصدر
    source_record = InventoryItem.query.filter_by(
        item_id=item_id,
        warehouse_id=from_warehouse_id
    ).first()

    available_qty = source_record.quantity if source_record else 0

    if quantity > available_qty:
        raise ValueError("insufficient_stock")

    # 1) سجل التحويل
    transfer = StockTransfer(
        item_id=item_id,
        from_warehouse_id=from_warehouse_id,
        to_warehouse_id=to_warehouse_id,
        quantity=quantity,
        note=note,
    )
    db.session.add(transfer)

    # 2) OUT من المستودع الأول
    out_movement = StockMovement(
        item_id=item_id,
        warehouse_id=from_warehouse_id,
        supplier_id=None,
        movement_type="OUT",
        quantity=quantity,
        note=f"Transfer OUT to warehouse {to_warehouse_id}",
    )
    db.session.add(out_movement)
    _apply_stock_movement(out_movement)

    # 3) IN إلى المستودع الثاني
    in_movement = StockMovement(
        item_id=item_id,
        warehouse_id=to_warehouse_id,
        supplier_id=None,
        movement_type="IN",
        quantity=quantity,
        note=f"Transfer IN from warehouse {from_warehouse_id}",
    )
    db.session.add(in_movement)
    _apply_stock_movement(in_movement)

    db.session.commit()

    return transfer.id


# =====================================================
#  NEW: جرد المخزون (Adjust)
# =====================================================
def adjust_stock(data):
    item_id = data.get("item_id")
    warehouse_id = data.get("warehouse_id")
    actual_qty = float(data.get("actual_qty", 0))

    record = InventoryItem.query.filter_by(
        item_id=item_id,
        warehouse_id=warehouse_id
    ).first()

    current_qty = record.quantity if record else 0
    diff = actual_qty - current_qty

    # لا يوجد فرق → لا نعمل شيء
    if diff == 0:
        return "no_change"

    movement_type = "IN" if diff > 0 else "OUT"

    movement = StockMovement(
        item_id=item_id,
        warehouse_id=warehouse_id,
        movement_type=movement_type,
        quantity=abs(diff),
        note=f"Stock adjust from {current_qty} to {actual_qty}"
    )
    db.session.add(movement)

    _apply_stock_movement(movement)
    db.session.commit()

    return movement.id


# =====================================================
#  NEW: تصحيح مباشر للمخزون (Correct)
# =====================================================
def correct_stock(data):
    item_id = data.get("item_id")
    warehouse_id = data.get("warehouse_id")
    new_qty = float(data.get("new_qty", 0))

    record = InventoryItem.query.filter_by(
        item_id=item_id,
        warehouse_id=warehouse_id
    ).first()

    if not record:
        record = InventoryItem(
            item_id=item_id,
            warehouse_id=warehouse_id,
            quantity=new_qty
        )
        db.session.add(record)
    else:
        record.quantity = new_qty

    record.updated_at = datetime.utcnow()
    db.session.commit()

    return record.id
# =====================================================
#   تقرير المخزون (Inventory Report)
# =====================================================

def report_stock(filters=None):
    """
    تقرير المخزون:
    - كميات الأصناف في كل مستودع
    - إمكانية الفلترة حسب الصنف أو المستودع
    """

    query = InventoryItem.query

    if filters:
        if filters.get("item_id"):
            query = query.filter_by(item_id=filters["item_id"])

        if filters.get("warehouse_id"):
            query = query.filter_by(warehouse_id=filters["warehouse_id"])

    records = query.all()

    report = []

    for r in records:
        report.append({
            "item_id": r.item_id,
            "item_name": r.item.name,
            "warehouse_id": r.warehouse_id,
            "warehouse_name": r.warehouse.name,
            "quantity": r.quantity,
            "updated_at": r.updated_at.strftime("%Y-%m-%d %H:%M"),
        })

    return report    