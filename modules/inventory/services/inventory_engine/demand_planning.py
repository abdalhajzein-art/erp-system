# demand_planning.py
# محرك تخطيط الطلب — النسخة النظيفة المتوافقة مع النظام الجديد

from datetime import datetime, timedelta
from statistics import stdev, mean

from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.models.inventory_model import InventoryItem


class DemandPlanningEngine:

    # ============================================================
    # 1) حساب الاستهلاك اليومي Average Daily Usage
    # ============================================================
    def calculate_daily_avg(self, item_id, warehouse_id, days=30):
        since = datetime.utcnow() - timedelta(days=days)

        moves = (
            StockMovement.query
            .filter(
                StockMovement.item_id == item_id,
                StockMovement.warehouse_id == warehouse_id,
                StockMovement.movement_type.in_(["OUT", "COM"]),
                StockMovement.created_at >= since
            )
            .all()
        )

        if not moves:
            return 0

        total_qty = sum(abs(m.quantity) for m in moves)
        return total_qty / days

    # ============================================================
    # 2) Safety Stock — Statistical Model
    # ============================================================
    def calculate_safety_stock(self, item_id, warehouse_id, days=60, service_level=1.65, lead_time=7):
        since = datetime.utcnow() - timedelta(days=days)

        moves = (
            StockMovement.query
            .filter(
                StockMovement.item_id == item_id,
                StockMovement.warehouse_id == warehouse_id,
                StockMovement.movement_type.in_(["OUT", "COM"]),
                StockMovement.created_at >= since
            )
            .all()
        )

        if not moves:
            return 0

        usage_map = {}
        for m in moves:
            d = m.created_at.date()
            usage_map.setdefault(d, 0)
            usage_map[d] += abs(m.quantity)

        daily_usage = list(usage_map.values())

        if len(daily_usage) < 2:
            return 0

        std = stdev(daily_usage)
        return service_level * std * (lead_time ** 0.5)

    # ============================================================
    # 3) Reorder Point (ROP)
    # ============================================================
    def calculate_rop(self, daily_usage, lead_time, safety_stock):
        return (daily_usage * lead_time) + safety_stock

    # ============================================================
    # 4) Forecast — بسيط (Daily Avg × Period)
    # ============================================================
    def calculate_forecast(self, daily_usage, period):
        return daily_usage * period

    # ============================================================
    # 5) حساب كمية الشراء المقترحة
    # ============================================================
    def calculate_purchase_qty(self, forecasted_demand, safety_stock, current_qty, reserved_qty=0):
        effective_qty = current_qty - reserved_qty
        qty = (forecasted_demand + safety_stock) - effective_qty
        return max(qty, 0)