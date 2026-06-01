# modules/inventory/services/inventory_engine/movement.py
# مخصص فقط للأدوات الآمنة: تحويل الحركة إلى JSON + خدمة قراءة نطاق التواريخ
# لا يوجد أي منطق تعديل مخزون أو إنشاء حركة جديدة هنا.

from extensions import db
from sqlalchemy import func

from modules.inventory.models.stock_movement_model import StockMovement


# ============================================================
# JSON CONVERTER — تحويل حركة المخزون إلى JSON
# ============================================================
def movement_to_json(m):
    return {
        "id": m.id,

        # Movement Info
        "movement_type": m.movement_type,
        "quantity": m.quantity,

        # Item
        "item_id": m.item_id,
        "item_name": m.item.name if m.item else "-",

        # Warehouse
        "warehouse_id": m.warehouse_id,
        "warehouse_name": m.warehouse.name if m.warehouse else "-",

        # Reference (SO / PO / Transfer)
        "reference_type": m.reference_type,
        "reference_id": m.reference_id,

        # Supplier (Receiving)
        "supplier_id": m.supplier_id,

        # Notes
        "note": m.note,

        # Date
        "created_at": m.created_at.strftime("%Y-%m-%d %H:%M:%S")
    }


# ============================================================
# MovementService — جلب نطاق التواريخ لحركات صنف داخل مستودع
# ============================================================
class MovementService:

    def get_date_range(self, item_id, warehouse_id):
        q = (
            StockMovement.query
            .with_entities(
                func.min(StockMovement.created_at).label("min_date"),
                func.max(StockMovement.created_at).label("max_date")
            )
            .filter(
                StockMovement.item_id == item_id,
                StockMovement.warehouse_id == warehouse_id
            )
            .first()
        )

        if q and q.min_date and q.max_date:
            return {
                "min_date": q.min_date.date(),
                "max_date": q.max_date.date()
            }

        return None