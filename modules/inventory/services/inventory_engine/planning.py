# -*- coding: utf-8 -*-
"""
modules/inventory/services/inventory_engine/planning.py — المصدر الواحد لمعادلات
تخطيط المخزون (المرحلة 4 — صرامة القلب المحاسبي والمخزني).

قبل هذا الموديول كانت المعادلات مكرّرة في ثلاثة محركات ومتناقضة: مخزون الأمان
يُحسب مرة بالقسمة على أيام الحركة فقط (safety_stock.py) ومرة على طول النافذة
(demand_planning.py)، ونقطة إعادة الطلب مكرّرة بثلاث نسخ، وكمية الشراء تتجاهل
الوارد المؤكد، و«النظرة العامة» تستخدم قاعدة تقريبية (الاستهلاك اليومي × 7) بدل
النموذج الإحصائي. الآن كل المحركات القديمة تفوّض إلى PlanningEngine.

التعريفات الموحّدة:
  الاستهلاك اليومي d    = إجمالي الكميات المصروفة خلال النافذة ÷ أيام النافذة
                          (كل أيام التقويم، واليوم بلا صرف = صفر)
  الانحراف σ            = الانحراف المعياري للسلسلة اليومية (عينة، n−1)
  مخزون الأمان SS       = z × σ × √(زمن التوريد)        — z = 1.65 لخدمة ≈ 95٪
  نقطة الطلب ROP        = d × زمن التوريد + SS
  التوقع F(مدة)         = d × المدة
  كمية الشراء           = max(0, F + SS − (الفعلي − المحجوز + الوارد))
  تغطية الأيام          = المتاح ÷ d                     (None إذا لا استهلاك)
  المركز                = stockout_risk إذا كان المتاح ≤ SS أو التغطية < زمن
                          التوريد، below_reorder_point إذا كان المتاح < ROP، وإلا ok

زمن التوريد الافتراضي DEFAULT_LEAD_TIME_DAYS ما لم يحدده المستدعي.
"""
import math
from datetime import date, datetime, timedelta

from sqlalchemy import case, func

from extensions import db
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement

DEFAULT_LEAD_TIME_DAYS = 7
DEFAULT_USAGE_WINDOW_DAYS = 30
DEFAULT_SERVICE_LEVEL = 1.65  # z لمستوى خدمة ≈ 95٪
DEFAULT_REVIEW_PERIOD_DAYS = 30

# أنواع الحركات التي تُعد استهلاكًا (بإشارة أثرها على الاستهلاك)
CONSUMPTION_TYPES = ("OUT", "COM")
# عكس حركة صرف يُعيد البضاعة للمخزون فيُخصم من الاستهلاك
CONSUMPTION_REVERSAL_TYPES = ("REV_IN",)

STATUS_OK = "ok"
STATUS_BELOW_REORDER = "below_reorder_point"
STATUS_STOCKOUT_RISK = "stockout_risk"


def _positive_int(value, default):
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default


# ============================================================
#   PlanningEngine — المعادلات
# ============================================================

class PlanningEngine:

    # ---------------------------------------------------------
    # 1) سلسلة الاستهلاك اليومية والاحصاءات
    # ---------------------------------------------------------
    @staticmethod
    def daily_series(daily_totals: dict, days: int, end: date = None) -> list:
        """سلسلة استخدام يومية بطول النافذة كاملة (اليوم بلا حركة = 0).

        daily_totals: {date: كمية}. النافذة تنتهي بيوم end (اليوم افتراضيًا) وتضم
        الأيام [end − days + 1, end].
        """
        days = _positive_int(days, DEFAULT_USAGE_WINDOW_DAYS)
        end = end or datetime.utcnow().date()
        start = end - timedelta(days=days - 1)
        series = []
        for offset in range(days):
            series.append(float(daily_totals.get(start + timedelta(days=offset), 0) or 0))
        return series

    @staticmethod
    def mean(series) -> float:
        values = [float(v or 0) for v in (series or [])]
        return round(sum(values) / len(values), 6) if values else 0.0

    @staticmethod
    def std_daily(series) -> float:
        """الانحراف المعياري (عينة n−1) للسلسلة اليومية؛ صفر لأقل من يومين."""
        values = [float(v or 0) for v in (series or [])]
        n = len(values)
        if n < 2:
            return 0.0
        avg = sum(values) / n
        variance = sum((x - avg) ** 2 for x in values) / (n - 1)
        return math.sqrt(variance)

    # ---------------------------------------------------------
    # 2) مخزون الأمان
    # ---------------------------------------------------------
    @staticmethod
    def safety_stock(std_daily_usage, lead_time_days, service_level=DEFAULT_SERVICE_LEVEL) -> float:
        lead_time = _positive_int(lead_time_days, DEFAULT_LEAD_TIME_DAYS)
        return round(float(service_level or DEFAULT_SERVICE_LEVEL) * float(std_daily_usage or 0) * math.sqrt(lead_time), 2)

    # ---------------------------------------------------------
    # 3) نقطة إعادة الطلب
    # ---------------------------------------------------------
    @staticmethod
    def reorder_point(daily_usage, lead_time_days, safety_stock) -> float:
        lead_time = _positive_int(lead_time_days, DEFAULT_LEAD_TIME_DAYS)
        return round(float(daily_usage or 0) * lead_time + float(safety_stock or 0), 2)

    # ---------------------------------------------------------
    # 4) التوقع
    # ---------------------------------------------------------
    @staticmethod
    def forecast(daily_usage, period) -> float:
        return round(float(daily_usage or 0) * _positive_int(period, DEFAULT_REVIEW_PERIOD_DAYS), 2)

    # ---------------------------------------------------------
    # 5) كمية الشراء المقترحة
    # ---------------------------------------------------------
    @staticmethod
    def purchase_qty(forecasted_demand, safety_stock, on_hand, reserved=0.0, incoming=0.0) -> float:
        """(التوقع + مخزون الأمان) − (الفعلي − المحجوز + الوارد المؤكد)، بحد أدنى صفر."""
        available = float(on_hand or 0) - float(reserved or 0) + float(incoming or 0)
        return round(max(float(forecasted_demand or 0) + float(safety_stock or 0) - available, 0.0), 2)

    # ---------------------------------------------------------
    # 6) تغطية الأيام ومركز المخزون
    # ---------------------------------------------------------
    @staticmethod
    def days_of_supply(available, daily_usage):
        usage = float(daily_usage or 0)
        if usage <= 0:
            return None
        return round(float(available or 0) / usage, 1)

    @staticmethod
    def classify(available, daily_usage, lead_time_days, safety_stock, reorder_point) -> str:
        """مركز رصيد: خطر نفاد / دون نقطة الطلب / سليم."""
        available = float(available or 0)
        if available <= 0:
            return STATUS_STOCKOUT_RISK
        lead_time = _positive_int(lead_time_days, DEFAULT_LEAD_TIME_DAYS)
        coverage = PlanningEngine.days_of_supply(available, daily_usage)
        if available <= float(safety_stock or 0) + 1e-9:
            return STATUS_STOCKOUT_RISK
        if coverage is not None and coverage < lead_time:
            return STATUS_STOCKOUT_RISK
        if available < float(reorder_point or 0):
            return STATUS_BELOW_REORDER
        return STATUS_OK

    # ---------------------------------------------------------
    # 7) قراءة الاستهلاك من دفتر الحركات
    # ---------------------------------------------------------
    @staticmethod
    def usage_totals(item_id, warehouse_id, days=DEFAULT_USAGE_WINDOW_DAYS, end: date = None, tenant_id=None):
        """يعيد ({date: كمية مصروفة}, إجمالي) لأنواع الاستهلاك خلال النافذة.

        الحركات المعكوسة لاحقًا تبقى محسوبة (العكس حركة دخول منفصلة تُخصم عبر
        REV_IN) حتى لا يتغيّر التاريخ بتغيّر الحاضر.
        """
        days = _positive_int(days, DEFAULT_USAGE_WINDOW_DAYS)
        end = end or datetime.utcnow().date()
        since = datetime.combine(end - timedelta(days=days - 1), datetime.min.time())
        until = datetime.combine(end, datetime.max.time())

        signed = func.sum(
            case(
                (StockMovement.movement_type.in_(CONSUMPTION_TYPES), func.abs(StockMovement.quantity)),
                (StockMovement.movement_type.in_(CONSUMPTION_REVERSAL_TYPES), -func.abs(StockMovement.quantity)),
                else_=0.0,
            )
        )
        query = (
            StockMovement.query
            .filter(
                StockMovement.item_id == item_id,
                StockMovement.warehouse_id == warehouse_id,
                StockMovement.created_at >= since,
                StockMovement.created_at <= until,
                StockMovement.movement_type.in_(CONSUMPTION_TYPES + CONSUMPTION_REVERSAL_TYPES),
            )
            .with_entities(func.date(StockMovement.created_at).label("day"), signed.label("qty"))
            .group_by(func.date(StockMovement.created_at))
        )
        if tenant_id is not None:
            query = query.filter(StockMovement.tenant_id == tenant_id)
        totals = {}
        for day, qty in query.all():
            totals[day if isinstance(day, date) else datetime.strptime(str(day), "%Y-%m-%d").date()] = float(qty or 0)
        return totals, round(sum(max(v, 0) for v in totals.values()), 6)

    # ---------------------------------------------------------
    # 8) الخطة الكاملة لرصيد
    # ---------------------------------------------------------
    @classmethod
    def plan(cls, item_id, warehouse_id, days=DEFAULT_USAGE_WINDOW_DAYS, lead_time_days=None,
             service_level=DEFAULT_SERVICE_LEVEL, tenant_id=None, end: date = None) -> dict:
        """خطة مخزون واحدة لرصيد (صنف × مستودع): إحصاءات الاستهلاك والمعادلات والمركز."""
        days = _positive_int(days, DEFAULT_USAGE_WINDOW_DAYS)
        lead_time = _positive_int(lead_time_days, DEFAULT_LEAD_TIME_DAYS)
        totals, total_usage = cls.usage_totals(item_id, warehouse_id, days=days, end=end, tenant_id=tenant_id)
        series = cls.daily_series(totals, days, end=end)

        on_hand = reserved = incoming = 0.0
        record = InventoryItem.query.filter_by(item_id=item_id, warehouse_id=warehouse_id).first()
        if record is not None and (tenant_id is None or record.tenant_id == tenant_id):
            on_hand = float(record.on_hand or 0)
            reserved = float(record.reserved or 0)
            incoming = float(record.incoming or 0)

        daily_usage = cls.mean(series)
        std_daily = cls.std_daily(series)
        safety = cls.safety_stock(std_daily, lead_time, service_level)
        rop = cls.reorder_point(daily_usage, lead_time, safety)
        forecasted = cls.forecast(daily_usage, days)
        available = on_hand - reserved
        return {
            "item_id": item_id,
            "warehouse_id": warehouse_id,
            "on_hand": on_hand,
            "reserved": reserved,
            "incoming": incoming,
            "available": round(available, 6),
            "days": days,
            "lead_time_days": lead_time,
            "service_level": service_level,
            "usage_total": total_usage,
            "daily_usage": daily_usage,
            "std_daily_usage": round(std_daily, 6),
            "safety_stock": safety,
            "reorder_point": rop,
            "forecast": forecasted,
            "purchase_qty": cls.purchase_qty(forecasted, safety, on_hand, reserved, incoming),
            "days_of_supply": cls.days_of_supply(available, daily_usage),
            "status": cls.classify(available, daily_usage, lead_time, safety, rop),
        }

    # ---------------------------------------------------------
    # 9) خطط مجموعة أرصدة في استعلام واحد (المرحلة 6 — تنبيهات اللوحة)
    # ---------------------------------------------------------
    @staticmethod
    def usage_totals_many(records, days=DEFAULT_USAGE_WINDOW_DAYS, end: date = None, tenant_id=None):
        """مثل usage_totals لكن لكل أرصدة الصفحة دفعة واحدة: استعلام مجمّع واحد
        يُرجع {(item_id, warehouse_id): {date: كمية}}."""
        days = _positive_int(days, DEFAULT_USAGE_WINDOW_DAYS)
        end = end or datetime.utcnow().date()
        since = datetime.combine(end - timedelta(days=days - 1), datetime.min.time())
        until = datetime.combine(end, datetime.max.time())

        item_ids = sorted({int(r.item_id) for r in records})
        warehouse_ids = sorted({int(r.warehouse_id) for r in records if r.warehouse_id is not None})
        if not item_ids or not warehouse_ids:
            return {}

        signed = func.sum(
            case(
                (StockMovement.movement_type.in_(CONSUMPTION_TYPES), func.abs(StockMovement.quantity)),
                (StockMovement.movement_type.in_(CONSUMPTION_REVERSAL_TYPES), -func.abs(StockMovement.quantity)),
                else_=0.0,
            )
        )
        query = (
            StockMovement.query
            .filter(
                StockMovement.item_id.in_(item_ids),
                StockMovement.warehouse_id.in_(warehouse_ids),
                StockMovement.created_at >= since,
                StockMovement.created_at <= until,
                StockMovement.movement_type.in_(CONSUMPTION_TYPES + CONSUMPTION_REVERSAL_TYPES),
            )
            .with_entities(
                StockMovement.item_id.label("item_id"),
                StockMovement.warehouse_id.label("warehouse_id"),
                func.date(StockMovement.created_at).label("day"),
                signed.label("qty"),
            )
            .group_by(StockMovement.item_id, StockMovement.warehouse_id, func.date(StockMovement.created_at))
        )
        if tenant_id is not None:
            query = query.filter(StockMovement.tenant_id == tenant_id)

        grouped = {}
        for row in query.all():
            day = row.day if isinstance(row.day, date) else datetime.strptime(str(row.day), "%Y-%m-%d").date()
            grouped.setdefault((row.item_id, row.warehouse_id), {})[day] = float(row.qty or 0)
        return grouped

    @classmethod
    def plan_many(cls, records, days=DEFAULT_USAGE_WINDOW_DAYS, lead_time_days=None,
                  service_level=DEFAULT_SERVICE_LEVEL, tenant_id=None, end: date = None) -> dict:
        """خطة لكل رصيد في السجلات المعطاة (بدون استعلام لكل رصيد):
        يُرجع {(item_id, warehouse_id): plan} بنفس حقول plan()."""
        days = _positive_int(days, DEFAULT_USAGE_WINDOW_DAYS)
        lead_time = _positive_int(lead_time_days, DEFAULT_LEAD_TIME_DAYS)
        usage = cls.usage_totals_many(records, days=days, end=end, tenant_id=tenant_id)

        plans = {}
        for record in records:
            totals = usage.get((record.item_id, record.warehouse_id), {})
            series = cls.daily_series(totals, days, end=end)
            on_hand, reserved, incoming = float(record.on_hand or 0), float(record.reserved or 0), float(record.incoming or 0)
            daily_usage = cls.mean(series)
            std_daily = cls.std_daily(series)
            safety = cls.safety_stock(std_daily, lead_time, service_level)
            rop = cls.reorder_point(daily_usage, lead_time, safety)
            forecasted = cls.forecast(daily_usage, days)
            available = on_hand - reserved
            plans[(record.item_id, record.warehouse_id)] = {
                "item_id": record.item_id,
                "warehouse_id": record.warehouse_id,
                "on_hand": on_hand,
                "reserved": reserved,
                "incoming": incoming,
                "available": round(available, 6),
                "days": days,
                "lead_time_days": lead_time,
                "service_level": service_level,
                "usage_total": round(sum(max(v, 0) for v in totals.values()), 6),
                "daily_usage": daily_usage,
                "std_daily_usage": round(std_daily, 6),
                "safety_stock": safety,
                "reorder_point": rop,
                "forecast": forecasted,
                "purchase_qty": cls.purchase_qty(forecasted, safety, on_hand, reserved, incoming),
                "days_of_supply": cls.days_of_supply(available, daily_usage),
                "status": cls.classify(available, daily_usage, lead_time, safety, rop),
            }
        return plans
