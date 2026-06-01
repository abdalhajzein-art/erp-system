from datetime import datetime, timedelta

from .forecast import ForecastEngine
from .safety_stock import SafetyStockEngine
from .reorder_point import ReorderPointEngine
from .demand_planning import DemandPlanningEngine
from .abc_analysis import ABCAnalysisEngine
from .aging import AgingEngine
from .overview import OverviewEngine

from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.models.inventory_model import InventoryItem


class IntelligenceService:

    def __init__(self):
        self.forecast = ForecastEngine()
        self.safety = SafetyStockEngine()
        self.reorder = ReorderPointEngine()
        self.demand = DemandPlanningEngine()
        self.abc = ABCAnalysisEngine()
        self.aging = AgingEngine()
        self.overview = OverviewEngine()

    # ---------------------------------------------------------
    # التوقعات (Forecasting)
    # ---------------------------------------------------------
    def get_daily_usage(self, item_id, warehouse_id, days=30):
        date_from = datetime.utcnow() - timedelta(days=days)
        return self.forecast.get_historical_usage(
            item_id=item_id,
            warehouse_id=warehouse_id,
            date_from=date_from
        )

    def get_stockout_date(self, current_qty, daily_usage):
        return self.forecast.forecast_stockout_date(current_qty, daily_usage)

    def get_reorder_point_math(self, daily_usage, lead_time_days, safety_stock):
        return self.forecast.forecast_reorder_point(daily_usage, lead_time_days, safety_stock)

    # ---------------------------------------------------------
    # مخزون الأمان (Safety Stock)
    # ---------------------------------------------------------
    def get_daily_std(self, item_id, warehouse_id, days=60):
        return self.safety.calculate_daily_std(item_id, warehouse_id, days)

    def get_safety_stock(self, std_daily_usage, lead_time_days, service_level=1.65):
        return self.safety.calculate_safety_stock(std_daily_usage, lead_time_days, service_level)

    # ---------------------------------------------------------
    # نقطة إعادة الطلب (ROP)
    # ---------------------------------------------------------
    def get_reorder_point(self, daily_usage, lead_time_days, safety_stock):
        return self.reorder.calculate_reorder_point(daily_usage, lead_time_days, safety_stock)

    # ---------------------------------------------------------
    # تخطيط الطلب (Demand Planning)
    # ---------------------------------------------------------
    def calculate_purchase_qty(self, forecasted_demand, safety_stock, current_qty):
        return self.demand.calculate_purchase_qty(forecasted_demand, safety_stock, current_qty)

    # ---------------------------------------------------------
    # تحليل ABC
    # ---------------------------------------------------------
    def classify_abc(self, items):
        return self.abc.classify(items)

    # ---------------------------------------------------------
    # تحليل التقادم (Aging)
    # ---------------------------------------------------------
    def calculate_item_aging(self, item_id, warehouse_id, on_hand, unit_cost):
        return self.aging.calculate_item_aging(item_id, warehouse_id, on_hand, unit_cost)

    # ---------------------------------------------------------
    # نظرة عامة (Overview)
    # ---------------------------------------------------------
    def get_overview_summary(self, warehouse_id):
        return self.overview.get_summary(warehouse_id)