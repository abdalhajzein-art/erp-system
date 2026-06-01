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
    #   KPIs
    # ---------------------------------------------------------
    def get_kpis(self, warehouse_id):
        total_items = (
            InventoryItem.query.filter_by(warehouse_id=warehouse_id).count()
        )

        total_value = (
            db.session.query(
                func.sum(InventoryItem.on_hand * Item.cost_price)
            )
            .join(Item, Item.id == InventoryItem.item_id)
            .filter(InventoryItem.warehouse_id == warehouse_id)
            .scalar() or 0
        )

        return {
            "total_items": total_items,
            "total_value": round(total_value, 2)
        }

    # ---------------------------------------------------------
    #   ABC Snapshot
    # ---------------------------------------------------------
    def get_abc_snapshot(self, warehouse_id):
        items = (
            db.session.query(
                Item.id,
                Item.cost_price,
                InventoryItem.on_hand
            )
            .join(InventoryItem, InventoryItem.item_id == Item.id)
            .filter(InventoryItem.warehouse_id == warehouse_id)
            .all()
        )

        values = [
            {"item_id": i.id, "value": (i.cost_price or 0) * (i.on_hand or 0)}
            for i in items
        ]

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

        items = InventoryItem.query.filter_by(warehouse_id=warehouse_id).all()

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
        last_90 = today - timedelta(days=90)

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
    #   Safety Snapshot
    # ---------------------------------------------------------
    def get_safety_snapshot(self, warehouse_id):
        today = datetime.utcnow()
        last_90 = today - timedelta(days=90)

        below = 0
        critical = 0

        inventory = InventoryItem.query.filter_by(warehouse_id=warehouse_id).all()

        for inv in inventory:
            total_out = (
                db.session.query(func.sum(func.abs(StockMovement.quantity)))
                .filter(
                    StockMovement.item_id == inv.item_id,
                    StockMovement.warehouse_id == warehouse_id,
                    StockMovement.movement_type == "OUT",
                    StockMovement.created_at >= last_90
                )
                .scalar() or 0
            )

            daily = total_out / 90 if total_out > 0 else 0

            safety = daily * 7
            crit = daily * 3

            if inv.on_hand < crit:
                critical += 1
            elif inv.on_hand < safety:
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
                StockMovement.movement_type == "OUT"
            )
            .scalar() or 0
        )

        return {
            "annual_usage": annual_usage
        }

    # ---------------------------------------------------------
    #   Top Items Snapshot
    # ---------------------------------------------------------
    def get_top_items_snapshot(self, warehouse_id):
        items = (
            db.session.query(
                Item.name,
                Item.code,
                Item.cost_price,
                InventoryItem.on_hand
            )
            .join(InventoryItem, InventoryItem.item_id == Item.id)
            .filter(InventoryItem.warehouse_id == warehouse_id)
            .all()
        )

        ranked = sorted(
            items,
            key=lambda x: (x.cost_price or 0) * (x.on_hand or 0),
            reverse=True
        )[:10]

        by_value = [
            {
                "name": i.name,
                "code": i.code,
                "value": round((i.cost_price or 0) * (i.on_hand or 0), 2)
            }
            for i in ranked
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

        for m in range(12):
            month_start = (today - timedelta(days=30 * m)).replace(day=1)

            total_value = (
                db.session.query(func.sum(InventoryItem.on_hand * Item.cost_price))
                .join(Item, Item.id == InventoryItem.item_id)
                .filter(InventoryItem.warehouse_id == warehouse_id)
                .scalar() or 0
            )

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