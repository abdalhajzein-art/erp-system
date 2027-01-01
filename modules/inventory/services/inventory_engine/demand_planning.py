# -*- coding: utf-8 -*-
# demand_planning.py
# محرك تخطيط الطلب — يفوّض كل معادلاته إلى المصدر الواحد inventory_engine/planning.py
# (المرحلة 4). كانت المعادلات مكرّرة هنا وفي safety_stock.py وreorder_point.py
# والنقاط، ومتناقضة في قاعدة أيام النافذة.

from modules.inventory.services.inventory_engine.planning import (
    DEFAULT_LEAD_TIME_DAYS,
    DEFAULT_REVIEW_PERIOD_DAYS,
    DEFAULT_USAGE_WINDOW_DAYS,
    PlanningEngine,
)


class DemandPlanningEngine:

    # ============================================================
    # 1) الاستهلاك اليومي = إجمالي المصروف ÷ أيام النافذة
    # ============================================================
    def calculate_daily_avg(self, item_id, warehouse_id, days=DEFAULT_USAGE_WINDOW_DAYS):
        totals, _ = PlanningEngine.usage_totals(item_id, warehouse_id, days=days)
        return PlanningEngine.mean(PlanningEngine.daily_series(totals, days))

    # ============================================================
    # 2) مخزون الأمان — النموذج الإحصائي من دفتر الحركات
    # ============================================================
    def calculate_safety_stock(self, item_id, warehouse_id, days=60, service_level=1.65,
                               lead_time=DEFAULT_LEAD_TIME_DAYS):
        totals, _ = PlanningEngine.usage_totals(item_id, warehouse_id, days=days)
        std = PlanningEngine.std_daily(PlanningEngine.daily_series(totals, days))
        return PlanningEngine.safety_stock(std, lead_time, service_level)

    # ============================================================
    # 3) نقطة إعادة الطلب
    # ============================================================
    def calculate_rop(self, daily_usage, lead_time, safety_stock):
        return PlanningEngine.reorder_point(daily_usage, lead_time, safety_stock)

    # ============================================================
    # 4) التوقع = الاستهلاك اليومي × المدة
    # ============================================================
    def calculate_forecast(self, daily_usage, period=DEFAULT_REVIEW_PERIOD_DAYS):
        return PlanningEngine.forecast(daily_usage, period)

    # ============================================================
    # 5) كمية الشراء المقترحة (تخصم الوارد المؤكد)
    # ============================================================
    def calculate_purchase_qty(self, forecasted_demand, safety_stock, current_qty, reserved_qty=0,
                               incoming_qty=0):
        return PlanningEngine.purchase_qty(forecasted_demand, safety_stock, current_qty,
                                           reserved=reserved_qty, incoming=incoming_qty)

    # ============================================================
    # 6) الخطة الكاملة لرصيد — كل الأرقام من مصدر واحد
    # ============================================================
    def plan(self, item_id, warehouse_id, days=DEFAULT_USAGE_WINDOW_DAYS,
             lead_time_days=DEFAULT_LEAD_TIME_DAYS, service_level=1.65, tenant_id=None):
        return PlanningEngine.plan(item_id, warehouse_id, days=days, lead_time_days=lead_time_days,
                                   service_level=service_level, tenant_id=tenant_id)
