# reorder_point.py
# حساب نقطة إعادة الطلب.

class ReorderPointEngine:

    def calculate_reorder_point(self, daily_usage: float, lead_time_days: int, safety_stock: float):
        return (daily_usage * lead_time_days) + safety_stock