# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from sqlalchemy import func
from extensions import db

from modules.items.models.items_model import Item
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement

from .abc_analysis import ABCAnalysisEngine
from .aging import AgingEngine
from .forecast import ForecastEngine
from .safety_stock import SafetyStockEngine
from .costing import CostingEngine
from .planning import (
    CONSUMPTION_TYPES,
    DEFAULT_LEAD_TIME_DAYS,
    DEFAULT_USAGE_WINDOW_DAYS,
    PlanningEngine,
    STATUS_BELOW_REORDER,
    STATUS_STOCKOUT_RISK,
)

# الأصناف التي بلا حركة صرف منذ هذا العدد من الأيام تُعد بطيئة/راكدة (مطابق لـ AgingEngine)
SLOW_MOVEMENT_DAYS = 90
DEAD_MOVEMENT_DAYS = 180


class OverviewEngine:

    def __init__(self):
        self.abc = ABCAnalysisEngine()
        self.aging_engine = AgingEngine()
        self.forecast_engine = ForecastEngine()
        self.safety_engine = SafetyStockEngine()

    # ---------------------------------------------------------
    #   MAIN SUMMARY
    # ---------------------------------------------------------
    def get_summary(self, warehouse_id):
        return {
            "kpis": self.get_kpis(warehouse_id),
            "abc": self.get_abc_snapshot(warehouse_id),
            "aging": self.get_aging_snapshot(warehouse_id),
            "movement": self.get_movement_snapshot(warehouse_id),
            "safety": self.get_safety_snapshot(warehouse_id),
            "forecast": self.get_forecast_snapshot(warehouse_id),
            "top_items": self.get_top_items_snapshot(warehouse_id),
            "trends": self.get_trends_snapshot(warehouse_id),
            "insights": self.get_insights_snapshot(warehouse_id)
        }

    # ---------------------------------------------------------
    #   Helpers — التقييم بالتكلفة من مصدر واحد
    # ---------------------------------------------------------
    @staticmethod
    def _tenant_id():
        from modules.inventory.services.core.operations_coordinator import resolve_tenant_id

        return resolve_tenant_id(None)

    @classmethod
    def _valued_rows(cls, warehouse_id):
        """صفوف (item_id, name, code, on_hand, unit_cost, value) بتكلفة التقييم الموحّدة."""
        tenant_id = cls._tenant_id()
        unit_cost = CostingEngine.valuation_expression().label("unit_cost")
        query = (
            db.session.query(
                Item.id, Item.name, Item.code, InventoryItem.on_hand, unit_cost,
            )
            .join(InventoryItem, InventoryItem.item_id == Item.id)
            .filter(InventoryItem.tenant_id == tenant_id, Item.tenant_id == tenant_id)
        )
        if warehouse_id:
            query = query.filter(InventoryItem.warehouse_id == warehouse_id)
        rows = []
        for item_id, name, code, on_hand, cost in query.all():
            rows.append({
                "item_id": item_id, "name": name, "code": code,
                "on_hand": float(on_hand or 0), "unit_cost": float(cost or 0),
                "value": round(float(on_hand or 0) * float(cost or 0), 2),
            })
        return rows

    # ---------------------------------------------------------
    #   KPIs
    # ---------------------------------------------------------
    def get_kpis(self, warehouse_id):
        query = InventoryItem.query
        if warehouse_id:
            query = query.filter(InventoryItem.warehouse_id == warehouse_id)
        total_items = query.count()

        total_value = sum(r["value"] for r in self._valued_rows(warehouse_id))

        return {
            "total_items": total_items,
            "total_value": round(total_value, 2)
        }

    # ---------------------------------------------------------
    #   ABC Snapshot — بالتكلفة (متوسط متحرك، ثم سعر الشراء)
    # ---------------------------------------------------------
    def get_abc_snapshot(self, warehouse_id):
        values = [{"item_id": r["item_id"], "value": r["value"]} for r in self._valued_rows(warehouse_id)]

        classified_list = self.abc.classify(values)

        groups = {"A": [], "B": [], "C": []}
        for item in classified_list:
            groups[item["class"]].append(item)

        return {
            "countA": len(groups["A"]),
            "countB": len(groups["B"]),
            "countC": len(groups["C"]),
            "valueA": sum(x["annual_value"] for x in groups["A"]),
            "valueB": sum(x["annual_value"] for x in groups["B"]),
            "valueC": sum(x["annual_value"] for x in groups["C"])
        }

    # ---------------------------------------------------------
    #   Aging Snapshot
    # ---------------------------------------------------------
    def get_aging_snapshot(self, warehouse_id):
        today = datetime.utcnow()

        buckets = {
            "bucket_0_30": 0,
            "bucket_31_90": 0,
            "bucket_91_180": 0,
            "bucket_181_plus": 0
        }

        items = InventoryItem.query.filter_by(warehouse_id=warehouse_id).all() if warehouse_id else InventoryItem.query.all()

        for inv in items:
            last_move = (
                db.session.query(func.max(StockMovement.created_at))
                .filter(
                    StockMovement.item_id == inv.item_id,
                    StockMovement.warehouse_id == warehouse_id
                )
                .scalar()
            )

            if not last_move:
                buckets["bucket_181_plus"] += 1
                continue

            age = (today - last_move).days

            if age <= 30:
                buckets["bucket_0_30"] += 1
            elif age <= 90:
                buckets["bucket_31_90"] += 1
            elif age <= 180:
                buckets["bucket_91_180"] += 1
            else:
                buckets["bucket_181_plus"] += 1

        return buckets

    # ---------------------------------------------------------
    #   Movement Snapshot
    # ---------------------------------------------------------
    def get_movement_snapshot(self, warehouse_id):
        today = datetime.utcnow()
        last_90 = today - timedelta(days=SLOW_MOVEMENT_DAYS)

        movements = (
            db.session.query(
                StockMovement.item_id,
                func.count(StockMovement.id)
            )
            .filter(
                StockMovement.warehouse_id == warehouse_id,
                StockMovement.created_at >= last_90
            )
            .group_by(StockMovement.item_id)
            .all()
        )

        dead = 0
        slow = 0
        fast = 0

        for item_id, count in movements:
            if count == 0:
                dead += 1
            elif count <= 3:
                slow += 1
            else:
                fast += 1

        return {
            "dead_stock": dead,
            "slow_moving": slow,
            "fast_moving": fast
        }

    # ---------------------------------------------------------
    #   Safety Snapshot — نموذج planning.py لكل رصيد (لا قاعدة تقريبية)
    # ---------------------------------------------------------
    def get_safety_snapshot(self, warehouse_id):
        tenant_id = self._tenant_id()
        query = InventoryItem.query.filter(InventoryItem.tenant_id == tenant_id)
        if warehouse_id:
            query = query.filter(InventoryItem.warehouse_id == warehouse_id)

        below = 0
        critical = 0

        for inv in query.all():
            plan = PlanningEngine.plan(
                inv.item_id, inv.warehouse_id,
                days=DEFAULT_USAGE_WINDOW_DAYS, lead_time_days=DEFAULT_LEAD_TIME_DAYS,
                tenant_id=tenant_id,
            )
            # من لا استهلاك له خلال النافذة لا يُحكم عليه بالعجز: يُقارن بالحد الأدنى المسجّل
            if plan["daily_usage"] <= 0:
                if float(inv.min_quantity or 0) > 0 and float(inv.on_hand or 0) < float(inv.min_quantity):
                    critical += 1
                continue
            if plan["status"] == STATUS_STOCKOUT_RISK:
                critical += 1
            elif plan["status"] == STATUS_BELOW_REORDER:
                below += 1

        return {
            "below_safety": below,
            "critical": critical
        }

    # ---------------------------------------------------------
    #   Forecast Snapshot
    # ---------------------------------------------------------
    def get_forecast_snapshot(self, warehouse_id):
        annual_usage = (
            db.session.query(func.sum(func.abs(StockMovement.quantity)))
            .filter(
                StockMovement.warehouse_id == warehouse_id,
                StockMovement.movement_type.in_(CONSUMPTION_TYPES)
            )
            .scalar() or 0
        )

        return {
            "annual_usage": annual_usage
        }

    # ---------------------------------------------------------
    #   Top Items Snapshot — بالتكلفة
    # ---------------------------------------------------------
    def get_top_items_snapshot(self, warehouse_id):
        ranked = sorted(self._valued_rows(warehouse_id), key=lambda x: x["value"], reverse=True)[:10]

        by_value = [
            {"name": r["name"], "code": r["code"], "value": r["value"]}
            for r in ranked
        ]

        return {
            "by_value": by_value
        }

    # ---------------------------------------------------------
    #   Trends Snapshot
    # ---------------------------------------------------------
    def get_trends_snapshot(self, warehouse_id):
        today = datetime.utcnow()

        months = []
        values = []

        total_value = sum(r["value"] for r in self._valued_rows(warehouse_id))

        for m in range(12):
            month_start = (today - timedelta(days=30 * m)).replace(day=1)
            months.append(month_start.strftime("%Y-%m"))
            values.append(round(total_value, 2))

        return {
            "months": list(reversed(months)),
            "stock_values": list(reversed(values))
        }

    # ---------------------------------------------------------
    #   Insights Snapshot
    # ---------------------------------------------------------
    def get_insights_snapshot(self, warehouse_id):
        movement = self.get_movement_snapshot(warehouse_id)
        dead = movement["dead_stock"]

        total = (
            InventoryItem.query.filter_by(warehouse_id=warehouse_id).count()
        )

        movement_insight = ""
        if total > 0:
            percent = round((dead / total) * 100, 1)
            movement_insight = f"{percent}% من الأصناف لم تتحرك منذ 90 يوم."

        return {
            "movement_insight": movement_insight
        }
