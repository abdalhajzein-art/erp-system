# -*- coding: utf-8 -*-
# safety_stock.py
# مخزون الأمان —يفوّض إلى المصدر الواحد للمعادلات inventory_engine/planning.py
# (المرحلة 4). كان يحسب الانحراف على أيام الحركة فقط فيقلل المخزون الاحترازي.

from modules.inventory.services.inventory_engine.planning import PlanningEngine


class SafetyStockEngine:

    # ============================================================
    # 1) الانحراف المعياري للاستهلاك اليومي (كل أيام النافذة، واليوم بلا صرف = 0)
    # ============================================================
    def calculate_daily_std(self, item_id: int, warehouse_id: int, days: int = 60):
        totals, _ = PlanningEngine.usage_totals(item_id, warehouse_id, days=days)
        return round(PlanningEngine.std_daily(PlanningEngine.daily_series(totals, days)), 6)

    # ============================================================
    # 2) مخزون الأمان = z × σ × √(زمن التوريد)
    # ============================================================
    def calculate_safety_stock(self, std_daily_usage: float, lead_time_days: int, service_level: float = 1.65):
        return PlanningEngine.safety_stock(std_daily_usage, lead_time_days, service_level)
