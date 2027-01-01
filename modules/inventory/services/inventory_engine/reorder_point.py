# -*- coding: utf-8 -*-
# reorder_point.py
# نقطة إعادة الطلب — تفوّض إلى المصدر الواحد للمعادلات inventory_engine/planning.py
# (المرحلة 4).

from modules.inventory.services.inventory_engine.planning import PlanningEngine


class ReorderPointEngine:

    def calculate_reorder_point(self, daily_usage: float, lead_time_days: int, safety_stock: float):
        """ROP = الاستهلاك اليومي × زمن التوريد + مخزون الأمان"""
        return PlanningEngine.reorder_point(daily_usage, lead_time_days, safety_stock)
