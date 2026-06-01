import sys, os
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE)

from app import app
from modules.inventory.services.inventory_engine.intelligence_service import IntelligenceService

service = IntelligenceService()

print("\n==============================")
print("  INTELLIGENCE ENGINE TEST")
print("==============================\n")

def test(name, func):
    print(f"--- Testing: {name}")
    try:
        result = func()
        print("OK:", result)
    except Exception as e:
        print("ERROR:", e)
    print("")

with app.app_context():

    # ============================
    # 1) FORECAST
    # ============================
    test("Forecast → daily_usage()", lambda: service.get_daily_usage(1, 1, 30))
    test("Forecast → stockout_date()", lambda: service.get_stockout_date(100, 5))
    test("Forecast → reorder_point_math()", lambda: service.get_reorder_point_math(5, 7, 20))

    # ============================
    # 2) SAFETY STOCK
    # ============================
    test("Safety → daily_std()", lambda: service.get_daily_std(1, 1, 60))
    test("Safety → safety_stock()", lambda: service.get_safety_stock(3, 7, 1.65))

    # ============================
    # 3) REORDER POINT
    # ============================
    test("ROP → calculate()", lambda: service.get_reorder_point(5, 7, 20))

    # ============================
    # 4) DEMAND PLANNING
    # ============================
    test("Demand → purchase_qty()", lambda: service.calculate_purchase_qty(500, 50, 200))

    # ============================
    # 5) ABC ANALYSIS
    # ============================
    test("ABC → classify()", lambda: service.classify_abc([
        {"item_id": 1, "annual_usage": 1000, "unit_cost": 5},
        {"item_id": 2, "annual_usage": 300, "unit_cost": 10},
        {"item_id": 3, "annual_usage": 50, "unit_cost": 20},
    ]))

    # ============================
    # 6) AGING
    # ============================
    test("Aging → calculate_item_aging()", lambda: service.calculate_item_aging(
        item_id=1,
        warehouse_id=1,
        on_hand=100,
        unit_cost=10
    ))

print("=== TEST FINISHED ===")