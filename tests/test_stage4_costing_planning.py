# -*- coding: utf-8 -*-
"""
المرحلة 4 — الحقيقة الواحدة للمخزون والتكلفة (PR #5).

يغطي:
  • المتوسط المتحرك للتكلفة: كل حركة تسجّل تكلفتها والرصيد قبلها وبعدها
  • التقييم بالتكلفة لا بسعر البيع (تقرير المخزون، لوحة التحكم، النظرة العامة)
  • مدقّق الدفتر: كشف التباين مع سجل الحركات وانقطاع السلسلة، وإعادة البناء
  • مخطط تخطيط واحد: مخزون الأمان، نقطة الطلب، كمية الشراء (والمحركات القديمة تفوّض)
  • حقلا العمر الافتراضي وتاريخ الانتهاء للصنف
  • ترقية الإقلاع الآمنة وترحيل Alembic (SQLite وPostgreSQL) صعودًا وهبوطًا
"""
from datetime import date, datetime, timedelta

import pytest
import sqlalchemy as sa

from extensions import db
from tests.conftest import make_item, make_tenant, make_user, make_warehouse


# ============================================================
#   مصانع
# ============================================================

def _inv(item_id, warehouse_id, tenant_id):
    from modules.inventory.models.inventory_model import InventoryItem

    return InventoryItem.query.filter_by(
        item_id=item_id, warehouse_id=warehouse_id, tenant_id=tenant_id
    ).first()


def _movements(item_id, warehouse_id):
    from modules.inventory.models.stock_movement_model import StockMovement

    return StockMovement.query.filter_by(item_id=item_id, warehouse_id=warehouse_id).order_by(StockMovement.id).all()


def _exec(op, **payload):
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

    result = OperationsCoordinator.execute(op, payload)
    db.session.commit()
    return result


@pytest.fixture()
def world(db):
    tenant = make_tenant(db, name="شركة التكلفة")
    wh = make_warehouse(db, tenant.id, "المستودع أ")
    wh2 = make_warehouse(db, tenant.id, "المستودع ب")
    item = make_item(db, tenant.id, name="صنف مقيَّم", code="COST-1")
    item.base_price = 100.0      # سعر البيع — يجب ألا يدخل أي تقييم
    item.cost_price = 3.0        # سعر الشراء — مرجع احتياطي فقط
    db.session.commit()
    return {"t": tenant, "wh": wh, "wh2": wh2, "item": item}


# ============================================================
#   1) المتوسط المتحرك
# ============================================================

class TestMovingAverage:

    def test_two_receipts_then_issue(self, db, world):
        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
              tenant_id=world["t"].id, unit_cost=5.0)
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        assert inv.on_hand == 10
        assert inv.avg_unit_cost == pytest.approx(5.0)
        assert inv.stock_value == pytest.approx(50.0)

        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
              tenant_id=world["t"].id, unit_cost=10.0)
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        # (50 + 100) / 20 = 7.5
        assert inv.avg_unit_cost == pytest.approx(7.5)
        assert inv.stock_value == pytest.approx(150.0)

        _exec("shipment", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=6,
              tenant_id=world["t"].id)
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        out_mv = _movements(world["item"].id, world["wh"].id)[-1]
        assert out_mv.movement_type == "OUT"
        assert out_mv.unit_cost == pytest.approx(7.5)
        assert out_mv.total_cost == pytest.approx(45.0)
        assert out_mv.on_hand_before == 20 and out_mv.on_hand_after == 14
        assert inv.on_hand == 14
        assert inv.avg_unit_cost == pytest.approx(7.5)   # الخروج لا يغيّر المتوسط
        assert inv.stock_value == pytest.approx(105.0)   # 150 − 45

    def test_receipt_without_explicit_cost_falls_back_to_average_then_cost_price(self, db, world):
        # أول استلام بلا تكلفة صريحة ← سعر الشراء المسجّل (لا سعر البيع)
        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
              tenant_id=world["t"].id)
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        assert inv.avg_unit_cost == pytest.approx(3.0)
        assert inv.avg_unit_cost != pytest.approx(100.0)

        # استلام لاحق بلا تكلفة ← متوسط الصنف القائم
        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
              tenant_id=world["t"].id, unit_cost=7.0)
        _exec("adjustment", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=5,
              tenant_id=world["t"].id)
        mv = _movements(world["item"].id, world["wh"].id)[-1]
        assert mv.unit_cost == pytest.approx(5.0)   # (30+70)/20

    def test_valuation_never_uses_selling_price(self, db, world):
        from modules.inventory.services.inventory_engine.costing import CostingEngine
        from modules.inventory.services.inventory_service import get_inventory_report

        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
              tenant_id=world["t"].id, unit_cost=4.0)
        value = CostingEngine.inventory_value(world["t"].id)
        assert value == pytest.approx(40.0)
        assert value != pytest.approx(1000.0)   # 10 × سعر البيع

        report, total_value = get_inventory_report({})
        assert total_value == pytest.approx(40.0)
        assert report[0]["unit_cost"] == pytest.approx(4.0)
        assert report[0]["stock_value"] == pytest.approx(40.0)

    def test_dashboard_inventory_value_uses_cost(self, app, db, world):
        from modules.dashboard.routes.dashboard_routes import _calc_inventory_value
        from modules.inventory.services.inventory_engine.costing import CostingEngine

        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
              tenant_id=world["t"].id, unit_cost=4.0)
        with app.test_request_context("/dashboard"):
            assert _calc_inventory_value(world["t"].id) == pytest.approx(40.0)
        assert CostingEngine.inventory_value(world["t"].id) == pytest.approx(40.0)

    def test_exhausting_stock_resets_value_to_zero(self, db, world):
        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=5,
              tenant_id=world["t"].id, unit_cost=8.0)
        _exec("shipment", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=5,
              tenant_id=world["t"].id)
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        assert inv.on_hand == 0
        assert inv.stock_value == 0


# ============================================================
#   2) كل حركة تسجّل تكلفتها والرصيد قبلها وبعدها
# ============================================================

class TestEveryMovementIsCosted:

    def test_all_operations_record_cost_and_balances(self, db, world):
        item_id, wh, t = world["item"].id, world["wh"].id, world["t"].id
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=20, tenant_id=t, unit_cost=6.0)

        _exec("reservation", item_id=item_id, warehouse_id=wh, qty=4, tenant_id=t)
        _exec("unreservation", item_id=item_id, warehouse_id=wh, qty=2, tenant_id=t)
        _exec("adjustment", item_id=item_id, warehouse_id=wh, qty=3, tenant_id=t, unit_cost=9.0)
        _exec("correction", item_id=item_id, warehouse_id=wh, current_qty=23, target_qty=30,
              reason="جرد افتتاحي", tenant_id=t, unit_cost=9.0)
        _exec("cycle_count", item_id=item_id, warehouse_id=wh, current_qty=30, target_qty=28, tenant_id=t)
        _exec("transfer", item_id=item_id, from_warehouse_id=wh, to_warehouse_id=world["wh2"].id,
              qty=5, tenant_id=t)
        _exec("shipment", item_id=item_id, warehouse_id=wh, qty=2, tenant_id=t)
        _exec("expiry_damage", item_id=item_id, warehouse_id=wh, qty=1, tenant_id=t)

        movements = _movements(item_id, wh)
        types = [m.movement_type for m in movements]
        for expected in ("IN", "RSV", "URS", "ADJ_IN", "CORR_IN", "CC_OUT", "TR_OUT", "OUT"):
            assert expected in types, (expected, types)

        for m in movements:
            assert m.unit_cost is not None, m.movement_type
            assert m.total_cost is not None, m.movement_type
            assert m.on_hand_before is not None and m.on_hand_after is not None, m.movement_type
            assert m.on_hand_after - m.on_hand_before == pytest.approx(m.signed_quantity)

        rsv = next(m for m in movements if m.movement_type == "RSV")
        assert rsv.unit_cost == 0 and rsv.total_cost == 0
        assert rsv.on_hand_before == rsv.on_hand_after

        # سلسلة before/after متصلة
        for prev, nxt in zip(movements, movements[1:]):
            assert prev.on_hand_after == pytest.approx(nxt.on_hand_before)

    def test_commit_records_cost_and_reduces_on_hand(self, db, world):
        from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

        item_id, wh, t = world["item"].id, world["wh"].id, world["t"].id
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=10, tenant_id=t, unit_cost=5.0)
        OperationsCoordinator.apply_rsv(item_id=item_id, warehouse_id=wh, qty=4, ref_type="SO", ref_id=1, tenant_id=t)
        OperationsCoordinator.apply_com(item_id=item_id, warehouse_id=wh, qty=4, ref_type="SO", ref_id=1, tenant_id=t)
        db.session.commit()

        com = _movements(item_id, wh)[-1]
        assert com.movement_type == "COM"
        assert com.total_cost == pytest.approx(20.0)
        assert com.on_hand_before == 10 and com.on_hand_after == 6
        assert com.signed_quantity == -4

    def test_transfer_carries_cost_to_destination(self, db, world):
        item_id, wh, wh2, t = world["item"].id, world["wh"].id, world["wh2"].id, world["t"].id
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=10, tenant_id=t, unit_cost=4.0)
        # للوجهة متوسط مختلف قبل التحويل
        _exec("receiving", item_id=item_id, warehouse_id=wh2, qty=10, tenant_id=t, unit_cost=10.0)
        _exec("transfer", item_id=item_id, from_warehouse_id=wh, to_warehouse_id=wh2, qty=10, tenant_id=t)

        tr_in = _movements(item_id, wh2)[-1]
        assert tr_in.movement_type == "TR_IN"
        assert tr_in.unit_cost == pytest.approx(4.0)   # تكلفة المصدر لا متوسط الوجهة
        dest = _inv(item_id, wh2, t)
        # (100 + 40) / 20 = 7
        assert dest.avg_unit_cost == pytest.approx(7.0)
        assert _inv(item_id, wh, t).on_hand == 0

    def test_tenant_resolved_from_session_when_missing(self, app, db, world):
        from tests.conftest import make_user
        from tests.test_system_owner_tenant_isolation import _request_as

        user = make_user(db, world["t"].id, username="costly")
        with _request_as(app, user, "/inventory-hub"):
            _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=2, unit_cost=5.0)
        assert _inv(world["item"].id, world["wh"].id, world["t"].id).on_hand == 2

    def test_operation_without_any_tenant_context_is_rejected(self, db, world):
        from modules.inventory.services.core.operations_coordinator import OperationsCoordinator, resolve_tenant_id

        with pytest.raises(ValueError, match="سياق شركة"):
            resolve_tenant_id(None)
        with pytest.raises(ValueError):
            OperationsCoordinator.apply_in(item_id=world["item"].id, warehouse_id=world["wh"].id,
                                           qty=1, ref_type="manual", ref_id=None)
        db.session.rollback()
        assert _inv(world["item"].id, world["wh"].id, world["t"].id) is None


# ============================================================
#   3) العكس
# ============================================================

class TestReversal:

    def test_reversing_receipt_marks_original_and_uses_original_cost(self, db, world):
        item_id, wh, t = world["item"].id, world["wh"].id, world["t"].id
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=10, tenant_id=t, unit_cost=5.0)
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=10, tenant_id=t, unit_cost=10.0)
        original = _movements(item_id, wh)[0]

        _exec("reversal", movement_id=original.id, reason="خطأ استلام", tenant_id=t)

        original = db.session.get(type(original), original.id)
        assert original.is_reversed is True
        assert original.reversed_at is not None
        rev = _movements(item_id, wh)[-1]
        assert rev.movement_type == "REV_OUT"
        assert rev.reference_type == "REV" and rev.reference_id == original.id
        assert rev.unit_cost == pytest.approx(5.0)   # التكلفة الأصلية لا المتوسط 7.5
        assert rev.total_cost == pytest.approx(50.0)

        inv = _inv(item_id, wh, t)
        assert inv.on_hand == 10
        assert inv.stock_value == pytest.approx(100.0)   # 150 − 50
        assert inv.avg_unit_cost == pytest.approx(10.0)

        with pytest.raises(ValueError, match="مسبقًا"):
            _exec("reversal", movement_id=original.id, reason="ثانية", tenant_id=t)
        db.session.rollback()

    def test_reversing_issue_brings_goods_back_at_issue_cost(self, db, world):
        item_id, wh, t = world["item"].id, world["wh"].id, world["t"].id
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=10, tenant_id=t, unit_cost=6.0)
        _exec("shipment", item_id=item_id, warehouse_id=wh, qty=4, tenant_id=t)
        out = _movements(item_id, wh)[-1]
        _exec("reversal", movement_id=out.id, reason="إرجاع", tenant_id=t)

        rev = _movements(item_id, wh)[-1]
        assert rev.movement_type == "REV_IN"
        assert rev.unit_cost == pytest.approx(6.0)
        assert _inv(item_id, wh, t).on_hand == 10
        assert _inv(item_id, wh, t).stock_value == pytest.approx(60.0)


# ============================================================
#   4) مدقّق الدفتر
# ============================================================

class TestLedgerAuditor:

    def _seed(self, world):
        item_id, wh, t = world["item"].id, world["wh"].id, world["t"].id
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=10, tenant_id=t, unit_cost=5.0)
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=10, tenant_id=t, unit_cost=10.0)
        _exec("shipment", item_id=item_id, warehouse_id=wh, qty=5, tenant_id=t)

    def test_consistent_ledger_matches(self, app, db, world):
        from modules.inventory.services.inventory_engine.costing import LedgerAuditor
        from modules.inventory.services.inventory_engine.audit_service import AuditService
        from tests.conftest import make_user
        from tests.test_system_owner_tenant_isolation import _request_as

        self._seed(world)
        report = LedgerAuditor(world["t"].id).audit()
        assert report["status"] == "MATCH" and report["mismatch_count"] == 0
        row = report["items"][0]
        assert row["ledger_qty"] == pytest.approx(15) and row["book_qty"] == pytest.approx(15)
        assert row["ledger_cost"] == pytest.approx(112.5) and row["book_value"] == pytest.approx(112.5)

        user = make_user(db, world["t"].id, username="auditor")
        with _request_as(app, user, "/inventory-hub"):
            legacy = AuditService().audit_inventory(world["wh"].id)
        assert legacy["integrity"] == "MATCH"
        assert legacy["items"][0]["system_qty"] == pytest.approx(15)
        assert legacy["items"][0]["theoretical_qty"] == pytest.approx(15)

    def test_quantity_tampering_is_detected_and_repaired(self, db, world):
        from modules.inventory.services.inventory_engine.costing import LedgerAuditor, rebuild_inventory_from_ledger

        self._seed(world)
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        inv.on_hand = 99
        db.session.commit()

        report = LedgerAuditor(world["t"].id).audit()
        assert report["status"] == "MISMATCH"
        row = report["mismatches"][0]
        assert row["qty_difference"] == pytest.approx(84)
        assert row["chain_broken"] == 0

        result = rebuild_inventory_from_ledger(world["t"].id)
        db.session.commit()
        assert result["rebuilt"] == 1
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        assert inv.on_hand == 15 and inv.avg_unit_cost == pytest.approx(7.5)
        assert LedgerAuditor(world["t"].id).audit()["status"] == "MATCH"
        assert rebuild_inventory_from_ledger(world["t"].id)["rebuilt"] == 0

    def test_value_tampering_and_chain_break_are_detected(self, db, world):
        from modules.inventory.services.inventory_engine.costing import LedgerAuditor

        self._seed(world)
        inv = _inv(world["item"].id, world["wh"].id, world["t"].id)
        inv.avg_unit_cost = 1.0
        db.session.commit()
        report = LedgerAuditor(world["t"].id).audit()
        row = report["mismatches"][0]
        assert row["value_difference"] == pytest.approx(15 - 112.5)

        movements = _movements(world["item"].id, world["wh"].id)
        movements[1].on_hand_before = 3.0
        db.session.commit()
        report = LedgerAuditor(world["t"].id).audit()
        assert report["mismatches"][0]["chain_broken"] >= 1

    def test_auditor_is_tenant_scoped_and_requires_tenant(self, db, world):
        from modules.inventory.services.inventory_engine.costing import LedgerAuditor
        from tests.conftest import make_item as mk_item

        other = make_tenant(db, name="شركة أخرى")
        other_item = mk_item(db, other.id, name="صنف آخر", code="OTHER-1")
        self._seed(world)
        _exec("receiving", item_id=other_item.id, warehouse_id=world["wh"].id, qty=7,
              tenant_id=other.id, unit_cost=2.0)

        report = LedgerAuditor(world["t"].id).audit()
        assert {r["item_id"] for r in report["items"]} == {world["item"].id}
        assert LedgerAuditor(other.id).audit()["items"][0]["ledger_qty"] == 7
        with pytest.raises(ValueError):
            LedgerAuditor(None)


# ============================================================
#   5) مخطط التخطيط — مصدر واحد
# ============================================================

class TestPlanningEngine:

    def test_daily_series_fills_zero_days(self):
        from modules.inventory.services.inventory_engine.planning import PlanningEngine

        end = date(2027, 1, 10)
        series = PlanningEngine.daily_series({date(2027, 1, 8): 10, date(2027, 1, 10): 20}, days=4, end=end)
        assert series == [0, 10, 0, 20]
        assert PlanningEngine.mean(series) == pytest.approx(7.5)

    def test_formulas(self):
        from modules.inventory.services.inventory_engine.planning import (
            PlanningEngine, STATUS_BELOW_REORDER, STATUS_OK, STATUS_STOCKOUT_RISK,
        )

        std = 2.0
        ss = PlanningEngine.safety_stock(std, lead_time_days=16, service_level=1.65)
        assert ss == pytest.approx(round(1.65 * 2 * 4, 2))
        rop = PlanningEngine.reorder_point(10, 16, ss)
        assert rop == pytest.approx(160 + ss)
        assert PlanningEngine.forecast(10, 30) == 300
        # كمية الشراء تخصم الوارد المؤكد
        assert PlanningEngine.purchase_qty(300, 20, 100, reserved=30, incoming=50) == pytest.approx(200)
        assert PlanningEngine.purchase_qty(10, 0, 100) == 0
        assert PlanningEngine.days_of_supply(50, 5) == 10
        assert PlanningEngine.days_of_supply(50, 0) is None

        assert PlanningEngine.classify(0, 5, 7, 20, 90) == STATUS_STOCKOUT_RISK
        assert PlanningEngine.classify(15, 5, 7, 20, 90) == STATUS_STOCKOUT_RISK      # ≤ SS
        assert PlanningEngine.classify(30, 5, 7, 20, 90) == STATUS_STOCKOUT_RISK      # تغطية 6 < 7
        assert PlanningEngine.classify(60, 5, 7, 20, 90) == STATUS_BELOW_REORDER
        assert PlanningEngine.classify(120, 5, 7, 20, 90) == STATUS_OK

    def test_plan_from_ledger_and_legacy_engines_delegate(self, db, world):
        from modules.inventory.services.inventory_engine.planning import PlanningEngine
        from modules.inventory.services.inventory_engine.safety_stock import SafetyStockEngine
        from modules.inventory.services.inventory_engine.reorder_point import ReorderPointEngine
        from modules.inventory.services.inventory_engine.demand_planning import DemandPlanningEngine
        from modules.inventory.services.inventory_engine.intelligence_service import IntelligenceService

        item_id, wh, t = world["item"].id, world["wh"].id, world["t"].id
        today = datetime.utcnow().date()
        # استهلاك 4 وحدات يوميًا خلال آخر 10 أيام (40 وحدة)
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=100, tenant_id=t, unit_cost=2.0)
        for offset in range(10):
            when = datetime.combine(today - timedelta(days=offset), datetime.min.time()) + timedelta(hours=10)
            from modules.inventory.models.stock_movement_model import StockMovement
            db.session.add(StockMovement(
                item_id=item_id, warehouse_id=wh, tenant_id=t, movement_type="OUT", quantity=4,
                on_hand_before=1, on_hand_after=0, unit_cost=2.0, total_cost=8.0, created_at=when,
            ))
        # حركة قديمة خارج النافذة لا تدخل
        db.session.add(StockMovement(
            item_id=item_id, warehouse_id=wh, tenant_id=t, movement_type="OUT", quantity=1000,
            on_hand_before=1, on_hand_after=0, unit_cost=2.0, total_cost=2000.0,
            created_at=datetime.utcnow() - timedelta(days=90),
        ))
        db.session.commit()

        plan = PlanningEngine.plan(item_id, wh, days=30, lead_time_days=7, tenant_id=t)
        assert plan["daily_usage"] == pytest.approx(40 / 30, abs=1e-6)
        assert plan["on_hand"] == 100
        assert plan["reorder_point"] == pytest.approx(plan["daily_usage"] * 7 + plan["safety_stock"], abs=0.01)
        assert plan["purchase_qty"] == pytest.approx(max(plan["forecast"] + plan["safety_stock"] - 100, 0), abs=0.01)
        assert plan["status"] in {"ok", "below_reorder_point"}

        # المحركات القديمة تعيد نفس الأرقام
        assert SafetyStockEngine().calculate_safety_stock(2.0, 7, 1.65) == PlanningEngine.safety_stock(2.0, 7, 1.65)
        assert ReorderPointEngine().calculate_reorder_point(3, 7, 5) == PlanningEngine.reorder_point(3, 7, 5)
        assert DemandPlanningEngine().calculate_forecast(3, 10) == PlanningEngine.forecast(3, 10)
        assert DemandPlanningEngine().calculate_purchase_qty(100, 10, 50, 10, 5) == PlanningEngine.purchase_qty(100, 10, 50, 10, 5)
        assert IntelligenceService().get_reorder_point_math(3, 7, 5) == 26
        assert DemandPlanningEngine().plan(item_id, wh, days=30, lead_time_days=7, tenant_id=t)["reorder_point"] == plan["reorder_point"]

    def test_overview_safety_snapshot_uses_plan(self, app, db, world):
        from modules.inventory.services.inventory_engine.overview import OverviewEngine
        from tests.conftest import make_user
        from tests.test_system_owner_tenant_isolation import _request_as

        item_id, wh, t = world["item"].id, world["wh"].id, world["t"].id
        _exec("receiving", item_id=item_id, warehouse_id=wh, qty=2, tenant_id=t, unit_cost=5.0)
        inv = _inv(item_id, wh, t)
        inv.min_quantity = 10
        db.session.commit()

        user = make_user(db, t, username="overview_user")
        with _request_as(app, user, "/inventory-hub"):
            snapshot = OverviewEngine().get_safety_snapshot(wh)
            kpis = OverviewEngine().get_kpis(wh)
        assert snapshot["critical"] == 1          # دون الحد الأدنى
        assert kpis["total_value"] == pytest.approx(10.0)
        assert kpis["total_value"] != pytest.approx(200.0)   # ليس سعر البيع


# ============================================================
#   6) حقلا العمر الافتراضي وتاريخ الانتهاء
# ============================================================

class TestItemShelfLifeFields:

    def test_create_update_and_validation(self, app, db, world):
        from modules.items.services.core.items_service import ItemsService
        from modules.items.models.items_model import Item, parse_expiry_date, parse_shelf_life_days
        from tests.test_system_owner_tenant_isolation import _request_as

        service = ItemsService()
        user = make_user(db, world["t"].id, username="items_user")

        with _request_as(app, user, "/items"):
            item_id = service.create({
                "name": "دواء مسكن", "shelf_life_days": "180", "expiry_date": "2027-06-30",
                "base_price": 20, "cost_price": 8,
            })
            item = db.session.get(Item, int(item_id))
            assert item.shelf_life_days == 180
            assert item.expiry_date == date(2027, 6, 30)
            assert item.to_dict()["expiry_date"] == "2027-06-30"

            service.update(item.id, {"shelf_life_days": 90, "expiry_date": ""})
            assert db.session.get(Item, item.id).shelf_life_days == 90
            assert db.session.get(Item, item.id).expiry_date is None

            with pytest.raises(ValueError):
                service.update(item.id, {"shelf_life_days": -3})
            with pytest.raises(ValueError):
                service.update(item.id, {"expiry_date": "not-a-date"})

        assert parse_expiry_date("31/12/2027") == date(2027, 12, 31)
        assert parse_shelf_life_days("") is None
        with pytest.raises(ValueError):
            parse_shelf_life_days("abc")

    def test_quick_create_accepts_fields(self, app, db, client, world):
        from tests.conftest import make_user
        from tests.test_system_owner_access import login

        make_user(db, world["t"].id, username="quick", role_name="Owner", permissions=("items.add", "items.view"))
        login(client, "quick@test.local", "Test#12345")
        resp = client.post("/items/api/quick-create", json={
            "name": "لبن طازج", "price": 5, "shelf_life_days": 7, "expiry_date": "2027-01-09",
        })
        assert resp.status_code == 200, resp.get_json()
        from modules.items.models.items_model import Item

        item = Item.query.filter_by(name="لبن طازج").first()
        assert item.shelf_life_days == 7 and item.expiry_date == date(2027, 1, 9)

        bad = client.post("/items/api/quick-create", json={"name": "منتج سيئ", "shelf_life_days": 0})
        assert bad.status_code in (400, 422)


# ============================================================
#   7) ترقية الإقلاع + ترحيل Alembic
# ============================================================

NEW_COLUMNS = (
    ("items", "shelf_life_days"), ("items", "expiry_date"),
    ("inventory", "avg_unit_cost"), ("stock_movements", "unit_cost"), ("stock_movements", "total_cost"),
)


def _drop_new_columns(engine):
    """يحاكي قاعدة قائمة قبل المرحلة 4 (SQLite ≥ 3.35 وPostgreSQL)."""
    with engine.begin() as conn:
        for table, column in NEW_COLUMNS:
            conn.execute(sa.text(f"ALTER TABLE {table} DROP COLUMN {column}"))


def _columns(engine, table):
    return {c["name"] for c in sa.inspect(engine).get_columns(table)}


class TestStartupUpgrade:

    def test_upgrade_adds_columns_and_zeroes_nulls_idempotently(self, app, db, world):
        from modules.inventory.schema_upgrade import upgrade_inventory_costing_schema

        engine = db.get_engine()
        self._seed_legacy(world)
        db.session.commit()
        db.session.expunge_all()
        _drop_new_columns(engine)

        # صف قديم بلا متوسط تكلفة: NULL بعد إضافة العمود
        db.session.commit()
        report = upgrade_inventory_costing_schema(bind=engine)
        db.session.remove()

        assert set(report["columns_added"]) == {f"{t}.{c}" for t, c in NEW_COLUMNS}
        for table, column in NEW_COLUMNS:
            assert column in _columns(engine, table), (table, column)
        assert report["backfilled"].get("inventory.avg_unit_cost") == 1
        assert report["backfilled"].get("stock_movements.unit_cost") == 1
        assert report["backfilled"].get("stock_movements.total_cost") == 1
        avg = db.session.execute(sa.text("SELECT avg_unit_cost FROM inventory")).scalar()
        assert avg == 0

        again = upgrade_inventory_costing_schema(bind=engine)
        assert again == {"columns_added": [], "backfilled": {}}

    def _seed_legacy(self, world):
        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=3,
              tenant_id=world["t"].id, unit_cost=2.0)

    def test_alembic_migration_up_down_up(self, app, db, world):
        import importlib.util
        import os
        from alembic.migration import MigrationContext
        from alembic.operations import Operations

        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "migrations", "versions", "g1b7d3e8f2a4_stage4_inventory_costing_shelf_life.py")
        spec = importlib.util.spec_from_file_location("migration_g1b7d3e8f2a4", path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        engine = db.get_engine()

        def run(step):
            # SQLite: إعادة إنشاء الجدول (batch) تلمس جدولًا أبًا لصفوف قائمة —
            # يُعطَّل فحص المفاتيح الأجنبية على الاتصال قبل الترحيل كما تفعل بيئة Alembic
            db.session.commit()
            with engine.connect() as conn:
                if engine.dialect.name == "sqlite":
                    conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
                with Operations.context(MigrationContext.configure(conn)):
                    step()
                conn.commit()   # كما يلتزم سياق Alembic الحقيقي (SQLite DDL معاملة قابلة للتراجع)
                if engine.dialect.name == "sqlite":
                    conn.exec_driver_sql("PRAGMA foreign_keys=ON")

        self._seed_legacy(world)
        db.session.commit()
        _drop_new_columns(engine)
        db.session.expunge_all()

        run(migration.upgrade)
        for table, column in NEW_COLUMNS:
            assert column in _columns(engine, table), (table, column)
        assert db.session.execute(sa.text("SELECT total_cost FROM stock_movements")).scalar() == 0

        run(migration.downgrade)
        for table, column in NEW_COLUMNS:
            assert column not in _columns(engine, table), (table, column)

        run(migration.upgrade)
        assert "avg_unit_cost" in _columns(engine, "inventory")
        assert "shelf_life_days" in _columns(engine, "items")
