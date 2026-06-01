# aging.py
# تحليل عمر المخزون وتحديد الأصناف الراكدة — VERSION 2 (Clean)

from datetime import datetime
from modules.inventory.models.stock_movement_model import StockMovement


class AgingEngine:

    def calculate_item_aging(self, item_id: int, warehouse_id: int, on_hand: float, unit_cost: float):

        # ============================
        # آخر حركة
        # ============================
        last_movement = (
            StockMovement.query
            .filter_by(item_id=item_id, warehouse_id=warehouse_id)
            .order_by(StockMovement.created_at.desc())
            .first()
        )

        if last_movement:
            days_since = (datetime.utcnow() - last_movement.created_at).days
        else:
            days_since = 9999  # لا يوجد حركة → راكد جدًا

        # ============================
        # الحالة
        # ============================
        if days_since <= 30:
            status = "ACTIVE"
        elif days_since <= 90:
            status = "SLOW"
        elif days_since <= 180:
            status = "VERY_SLOW"
        else:
            status = "DEAD_STOCK"

        # ============================
        # القيمة الراكدة
        # ============================
        dead_value = on_hand * unit_cost

        # ============================
        # آخر 5 حركات
        # ============================
        movements_raw = (
            StockMovement.query
            .filter_by(item_id=item_id, warehouse_id=warehouse_id)
            .order_by(StockMovement.created_at.desc())
            .limit(5)
            .all()
        )

        movements = []
        for m in movements_raw:
            movements.append({
                "type": m.movement_type,
                "qty": m.quantity,
                "date": m.created_at.strftime("%Y-%m-%d")
            })

        # ============================
        # العقد النهائي (Contract V2)
        # ============================
        return {
            "item_id": item_id,
            "warehouse_id": warehouse_id,
            "on_hand": on_hand,
            "unit_cost": unit_cost,
            "days_since_last_movement": days_since,
            "status": status,
            "dead_value": round(dead_value, 2),
            "movements": movements
        }