import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
from app import create_app
from extensions import db

from modules.inventory.models.inventory_model import InventoryItem
from modules.items.models.items_model import Item
from modules.warehouses.models.warehouses_model import Warehouse
from modules.inventory.services.inventory_engine.intelligence_service import IntelligenceService

print("\n====================================================")
print("🧠 INTELLIGENCE TEST — SAFE SMART LAYER CHECK")
print("====================================================")

app = create_app()
app.app_context().push()

# ------------------------------------------------------------
# 1) اختيار عنصر ومخزن
# ------------------------------------------------------------
inv = InventoryItem.query.first()

if not inv:
    print("❌ لا يوجد أي InventoryItem في النظام.")
    exit(1)

item = Item.query.get(inv.item_id)
warehouse = Warehouse.query.get(inv.warehouse_id)

print(f"\n🎯 Testing Intelligence for Item={item.id} ({item.name}), Warehouse={warehouse.id} ({warehouse.name})")
print(f"   on_hand={inv.on_hand}")

intel = IntelligenceService()

# ------------------------------------------------------------
# 0) السيناريو النهائي المرتّب
# ------------------------------------------------------------
from modules.inventory.models.stock_movement_model import StockMovement
import math, random

print("\n🧞‍♂️ Generating synthetic intelligence scenarios...")

# حذف الحركات القديمة
StockMovement.query.filter_by(
    item_id=item.id,
    warehouse_id=warehouse.id,
    movement_type="OUT"
).delete()
db.session.commit()

base_date = datetime.utcnow()

print("📊 Scenario Timeline: Seasonal → High Variance → Drop → Spike → Zero Demand → Recovery")

# ------------------------------------------------------------
# 1) موسمية — 60 يوم (أقدم شيء)
# ------------------------------------------------------------
for i in range(140, 200):
    qty = 20 + 10 * math.sin(i / 6)
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))
print("✔ Seasonal (140–200 days)")

# ------------------------------------------------------------
# 2) تذبذب عالي — 30 يوم
# ------------------------------------------------------------
for i in range(110, 140):
    qty = random.randint(5, 120)
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))
print("✔ High Variance (110–140 days)")

# ------------------------------------------------------------
# 3) هبوط مفاجئ — 30 يوم
# ------------------------------------------------------------
for i in range(80, 110):
    qty = random.randint(1, 8)
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))
print("✔ Sudden Drop (80–110 days)")

# ------------------------------------------------------------
# 4) Spike — 5 أيام
# ------------------------------------------------------------
for i in range(75, 80):
    qty = random.randint(150, 300)
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))
print("✔ Spike (75–80 days)")

# ------------------------------------------------------------
# 5) انقطاع كامل — 30 يوم
# ------------------------------------------------------------
for i in range(45, 75):
    qty = 0
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))
print("✔ Zero Demand (45–75 days)")

# ------------------------------------------------------------
# 6) تعافي تدريجي — آخر 45 يوم (الأقرب للوقت الحالي)
# ------------------------------------------------------------

# طلب منخفض
for i in range(30, 45):
    qty = random.randint(5, 12)
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))

# طلب متوسط
for i in range(15, 30):
    qty = random.randint(12, 20)
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))

# طلب طبيعي مستقر
for i in range(0, 15):
    qty = random.randint(18, 25)
    db.session.add(StockMovement(
        item_id=item.id, warehouse_id=warehouse.id,
        movement_type="OUT", quantity=qty,
        created_at=base_date - timedelta(days=i)
    ))

print("✔ Recovery (0–45 days)")

db.session.commit()
print("✔ Final Composite Scenario Generated Successfully!")

# ------------------------------------------------------------
# 2) Forecast
# ------------------------------------------------------------
print("\n------------------------------")
print("📈 Forecast & Usage")
print("------------------------------")

historical = intel.get_daily_usage(item.id, warehouse.id, days=60)
print(f"✔ Historical usage points: {len(historical)}")

advanced = intel.forecast.run_advanced_forecast(historical, horizon=7)
print(f"✔ Forecast stats: avg={advanced['stats'].get('avg')}, std={advanced['stats'].get('std')}, cv={advanced['stats'].get('cv')}")
print(f"✔ Trend={advanced['stats'].get('trend')}, Seasonality={advanced['stats'].get('seasonality')}")
print(f"✔ Insights count: {len(advanced['insights'])}")

# ------------------------------------------------------------
# 3) Safety Stock
# ------------------------------------------------------------
print("\n------------------------------")
print("🛡 Safety Stock")
print("------------------------------")

std = intel.get_daily_std(item.id, warehouse.id, days=60)
ss = intel.get_safety_stock(std_daily_usage=std, lead_time_days=7, service_level=1.65)

print(f"✔ Daily STD: {round(std, 2)}")
print(f"✔ Safety Stock (LT=7, SL=1.65): {round(ss, 2)}")

# ------------------------------------------------------------
# 4) Reorder Point
# ------------------------------------------------------------
print("\n------------------------------")
print("📍 Reorder Point")
print("------------------------------")

daily_usage = sum(h["qty"] for h in historical) / len(historical)
rop = intel.get_reorder_point(daily_usage=daily_usage, lead_time_days=7, safety_stock=ss)

print(f"✔ Daily Usage (approx): {round(daily_usage, 2)}")
print(f"✔ ROP: {round(rop, 2)}")

# ------------------------------------------------------------
# 5) Demand Planning
# ------------------------------------------------------------
print("\n------------------------------")
print("🧮 Demand Planning")
print("------------------------------")

forecast_simple = daily_usage * 30
purchase_qty = intel.calculate_purchase_qty(
    forecasted_demand=forecast_simple,
    safety_stock=ss,
    current_qty=inv.on_hand
)

print(f"✔ Simple 30-day forecast: {round(forecast_simple, 2)}")
print(f"✔ Suggested Purchase Qty: {round(purchase_qty, 2)}")

# ------------------------------------------------------------
# 6) ABC
# ------------------------------------------------------------
print("\n------------------------------")
print("🔤 ABC Snapshot")
print("------------------------------")

overview = intel.get_overview_summary(warehouse.id)
abc = overview["abc"]

print(f"✔ A: count={abc['countA']}, value={round(abc['valueA'], 2)}")
print(f"✔ B: count={abc['countB']}, value={round(abc['valueB'], 2)}")
print(f"✔ C: count={abc['countC']}, value={round(abc['valueC'], 2)}")

# ------------------------------------------------------------
# 7) Aging
# ------------------------------------------------------------
print("\n------------------------------")
print("⏳ Aging")
print("------------------------------")

aging = intel.calculate_item_aging(
    item_id=item.id,
    warehouse_id=warehouse.id,
    on_hand=inv.on_hand,
    unit_cost=item.cost_price or 0
)

print(f"✔ Status: {aging['status']}")
print(f"✔ Days since last movement: {aging['days_since_last_movement']}")
print(f"✔ Dead value: {aging['dead_value']}")

# ------------------------------------------------------------
# 8) Overview
# ------------------------------------------------------------
print("\n------------------------------")
print("🌐 Overview Summary")
print("------------------------------")

kpis = overview["kpis"]
aging_snapshot = overview["aging"]
movement_snapshot = overview["movement"]
safety_snapshot = overview["safety"]
forecast_snapshot = overview["forecast"]
insights_snapshot = overview["insights"]

print(f"✔ KPIs: total_items={kpis['total_items']}, total_value={kpis['total_value']}")
print(f"✔ Aging buckets: {aging_snapshot}")
print(f"✔ Movement: {movement_snapshot}")
print(f"✔ Safety: {safety_snapshot}")
print(f"✔ Forecast annual usage: {forecast_snapshot['annual_usage']}")
print(f"✔ Insights: {insights_snapshot.get('movement_insight', '')}")

print("\n🎉 INTELLIGENCE TEST COMPLETED SAFELY!\n")