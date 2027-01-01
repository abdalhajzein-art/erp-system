# ============================================================
# PURE PYTHON FORECAST ENGINE — No numpy, no pandas
# ============================================================

from datetime import datetime
from sqlalchemy import case, func
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.services.inventory_engine.planning import (
    CONSUMPTION_REVERSAL_TYPES,
    CONSUMPTION_TYPES,
    PlanningEngine,
)


class ForecastEngine:

    # ============================================================
    # 0) نقطة إعادة الطلب — المصدر الواحد planning.py (كانت الدالة مستدعاة
    #    من IntelligenceService ولا وجود لها)
    # ============================================================
    def forecast_reorder_point(self, daily_usage, lead_time_days, safety_stock):
        return PlanningEngine.reorder_point(daily_usage, lead_time_days, safety_stock)

    # ============================================================
    # 1) استخراج الاستهلاك اليومي من StockMovement
    # ============================================================
    def get_historical_usage(self, item_id, warehouse_id, date_from=None, date_to=None):

        q = StockMovement.query.filter(
            StockMovement.item_id == item_id,
            StockMovement.warehouse_id == warehouse_id,
            StockMovement.movement_type.in_(CONSUMPTION_TYPES + CONSUMPTION_REVERSAL_TYPES)
        )

        if date_from:
            q = q.filter(StockMovement.created_at >= date_from)

        if date_to:
            q = q.filter(StockMovement.created_at <= date_to)

        rows = q.with_entities(
            func.date(StockMovement.created_at),
            func.sum(
                case(
                    (StockMovement.movement_type.in_(CONSUMPTION_TYPES), func.abs(StockMovement.quantity)),
                    (StockMovement.movement_type.in_(CONSUMPTION_REVERSAL_TYPES), -func.abs(StockMovement.quantity)),
                    else_=0.0,
                )
            )
        ).group_by(func.date(StockMovement.created_at)).all()

        if not rows:
            return []

        data = []
        for d, qty in rows:
            data.append({
                "date": str(d),
                "qty": float(qty or 0),  # المصروف موجب، وعكس الصرف سالب
            })

        data.sort(key=lambda x: x["date"])
        return data

    # ============================================================
    # 2) Holt-Winters Triple Exponential Smoothing (Pure Python)
    # ============================================================
    def holt_winters(self, series, alpha=0.3, beta=0.1, gamma=0.1, season_length=7, horizon=30):

        if len(series) < season_length * 2:
            season_length = max(2, len(series) // 2)

        level = sum(series[:season_length]) / season_length

        trend = (sum(series[season_length:season_length * 2]) - sum(series[:season_length])) / (season_length ** 2)

        seasonals = []
        season_avg = sum(series[:season_length]) / season_length
        for i in range(season_length):
            seasonals.append(series[i] - season_avg)

        result = []
        for i in range(len(series)):
            val = series[i]
            season = seasonals[i % season_length]

            last_level = level
            level = alpha * (val - season) + (1 - alpha) * (level + trend)
            trend = beta * (level - last_level) + (1 - beta) * trend
            seasonals[i % season_length] = gamma * (val - level) + (1 - gamma) * season

            result.append(level + trend + seasonals[i % season_length])

        forecast = []
        for i in range(1, horizon + 1):
            season = seasonals[(len(series) + i) % season_length]
            forecast.append(level + i * trend + season)

        return result, forecast

    # ============================================================
    # 3) حساب KPIs
    # ============================================================
    def compute_kpis(self, series):

        n = len(series)
        if n == 0:
            return {"avg": 0, "std": 0, "cv": 0}

        avg = sum(series) / n
        variance = sum((x - avg) ** 2 for x in series) / n
        std = variance ** 0.5
        cv = (std / avg * 100) if avg > 0 else 0

        return {
            "avg": round(avg, 2),
            "std": round(std, 2),
            "cv": round(cv, 2),
        }

    # ============================================================
    # 4) Trend Detection
    # ============================================================
    def detect_trend(self, series):
        if len(series) < 2:
            return "Stable"

        if series[-1] > series[0]:
            return "Up"
        elif series[-1] < series[0]:
            return "Down"
        return "Stable"

    # ============================================================
    # 5) Seasonality Detection (Pure Python)
    # ============================================================
    def detect_seasonality(self, series, season_length=7):

        if len(series) < season_length * 2:
            return "Weak"

        diffs = []
        for i in range(season_length):
            diffs.append(abs(series[i] - series[i + season_length]))

        strength = sum(diffs) / season_length
        avg = sum(series) / len(series)

        if strength > avg * 0.3:
            return "Strong"
        elif strength > avg * 0.1:
            return "Moderate"
        return "Weak"

    # ============================================================
    # 6) Insights
    # ============================================================
    def build_insights(self, trend, seasonality, cv):

        insights = []

        if trend == "Up":
            insights.append("الطلب في اتجاه تصاعدي — يفضل مراقبة المخزون.")
        elif trend == "Down":
            insights.append("الطلب في انخفاض — يمكن تخفيض المخزون تدريجياً.")
        else:
            insights.append("الطلب مستقر نسبياً.")

        if seasonality == "Strong":
            insights.append("الموسمية قوية — يفضل رفع المخزون في الفترات النشطة.")
        elif seasonality == "Moderate":
            insights.append("هناك موسمية متوسطة — راقب التغيرات الشهرية.")
        else:
            insights.append("لا توجد موسمية واضحة.")

        if cv > 40:
            insights.append("الطلب متذبذب — يفضل رفع Safety Stock.")
        elif cv < 20:
            insights.append("الطلب مستقر — يمكن تخفيض Safety Stock.")

        return insights

    # ============================================================
    # 7) API Wrapper — Smart logic based on data size
    # ============================================================
    def run_advanced_forecast(self, historical, horizon=30):

        if not historical:
            return {"historical": [], "forecast": [], "stats": {}, "insights": []}

        series = [h["qty"] for h in historical]
        n = len(series)

        if n == 1:
            base_value = series[0]
            forecast_values = [base_value for _ in range(horizon)]

        elif n == 2:
            avg = sum(series) / 2
            forecast_values = [avg for _ in range(horizon)]

        elif 3 <= n < 5:
            window = min(3, n)
            avg = sum(series[-window:]) / window
            forecast_values = [avg for _ in range(horizon)]

        else:
            _, forecast_values = self.holt_winters(series, horizon=horizon)

        kpis = self.compute_kpis(series)
        trend = self.detect_trend(series)
        seasonality = self.detect_seasonality(series)

        std = kpis["std"]
        upper = [f + 1.96 * std for f in forecast_values]
        lower = [max(0, f - 1.96 * std) for f in forecast_values]

        insights = self.build_insights(trend, seasonality, kpis["cv"])

        forecast_json = []
        last_date = datetime.strptime(historical[-1]["date"], "%Y-%m-%d")

        for i, f in enumerate(forecast_values):
            d = last_date.fromordinal(last_date.toordinal() + i + 1)
            forecast_json.append({
                "date": d.strftime("%Y-%m-%d"),
                "forecast": round(f, 2),
                "upper": round(upper[i], 2),
                "lower": round(lower[i], 2),
            })

        return {
            "historical": historical,
            "forecast": forecast_json,
            "stats": {
                "avg": kpis["avg"],
                "std": kpis["std"],
                "cv": kpis["cv"],
                "trend": trend,
                "seasonality": seasonality,
            },
            "insights": insights,
        }