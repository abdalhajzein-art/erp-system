# safety_stock.py
# حساب Safety Stock باستخدام الانحراف المعياري.

from datetime import datetime, timedelta
from sqlalchemy import func
import math

from modules.inventory.models.stock_movement_model import StockMovement


class SafetyStockEngine:

    # ============================================================
    # 1) حساب الانحراف المعياري للاستهلاك اليومي
    # ============================================================
    def calculate_daily_std(self, item_id: int, warehouse_id: int, days: int = 60):

        since = datetime.utcnow() - timedelta(days=days)

        rows = (
            StockMovement.query
            .filter(
                StockMovement.item_id == item_id,
                StockMovement.warehouse_id == warehouse_id,
                StockMovement.created_at >= since,
                StockMovement.movement_type.in_(["OUT", "COM"])
            )
            .with_entities(
                func.date(StockMovement.created_at),
                func.sum(StockMovement.quantity)
            )
            .group_by(func.date(StockMovement.created_at))
            .all()
        )

        daily_values = [abs(row[1]) for row in rows]  # OUT/COM بالسالب → نخليها موجبة

        if len(daily_values) < 2:
            return 0

        mean = sum(daily_values) / len(daily_values)
        variance = sum((x - mean) ** 2 for x in daily_values) / (len(daily_values) - 1)

        return math.sqrt(variance)

    # ============================================================
    # 2) حساب Safety Stock
    # ============================================================
    def calculate_safety_stock(self, std_daily_usage: float, lead_time_days: int, service_level: float = 1.65):

        return round(service_level * std_daily_usage * math.sqrt(lead_time_days), 2)