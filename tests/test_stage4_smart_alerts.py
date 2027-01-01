# -*- coding: utf-8 -*-
"""
المرحلة 4 — التنبيهات الذكية بمفردات القطاع (PR #5).

يغطي اللوحة المشتركة بين لوحة التحكم ومركز المخزون:
  • خطر النفاد (حرج دون نقطة الطلب/التغطية، تحذير دون نقطة الطلب أو الحد الأدنى)
  • بطء الدوران (راكد بعد 180 يومًا)
  • انتهاء الصلاحية (تاريخ صريح أو عمر افتراضي منذ آخر دخول)
  • اختلاف الدفتر (من مدقّق التكلفة)
  • صياغة تتكيّف مع قطاع الشركة: صيدلة / مطعم / عام
  • العزل: لكل شركة تنبيهاتها فقط، والمسار محمي بالدخول والصلاحية
  • ظهور اللوحة في الصفحتين
"""
from datetime import datetime, timedelta

import pytest

from extensions import db
from tests.conftest import make_item, make_tenant, make_user, make_warehouse
from tests.test_system_owner_access import login
from tests.test_system_owner_tenant_isolation import _request_as


def _exec(op, **payload):
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

    result = OperationsCoordinator.execute(op, payload)
    db.session.commit()
    return result


def _usage(item_id, warehouse_id, tenant_id, qty_per_day, days=10, start_days_ago=0):
    """يحقن حركات صرف يومية قديمة في سجل الحركات (تاريخ لا يمكن إنشاؤه عبر المنسّق)."""
    from modules.inventory.models.stock_movement_model import StockMovement

    today = datetime.utcnow().date()
    for offset in range(start_days_ago, start_days_ago + days):
        when = datetime.combine(today - timedelta(days=offset), datetime.min.time()) + timedelta(hours=9)
        db.session.add(StockMovement(
            item_id=item_id, warehouse_id=warehouse_id, tenant_id=tenant_id, movement_type="OUT",
            quantity=qty_per_day, on_hand_before=1, on_hand_after=0, unit_cost=0, total_cost=0, created_at=when,
        ))
    db.session.commit()


def _kinds(payload):
    return [a["kind"] for a in payload["alerts"]]


@pytest.fixture()
def world(db):
    t = make_tenant(db, name="شركة التنبيهات")
    wh = make_warehouse(db, t.id, "المستودع الرئيسي")
    user = make_user(db, t.id, username="watcher", role_name="Owner",
                     permissions=("inventory.view", "inventory.edit", "dashboard.view", "stock.edit"))
    db.session.commit()
    return {"t": t, "wh": wh, "user": user, "item": make_item(db, t.id, name="صنف مراقب", code="AL-1")}


# ============================================================
#   1) المصادر الأربعة
# ============================================================

class TestAlertSources:

    def test_empty_state(self, db, world):
        from modules.alerts.services.smart_alerts import build_smart_alerts

        payload = build_smart_alerts(world["t"].id)
        assert payload["alerts"] == []
        assert payload["summary"]["total"] == 0
        assert payload["summary"]["critical"] == 0

    def test_stockout_risk_and_below_reorder(self, db, world):
        from modules.alerts.services.smart_alerts import KIND_STOCKOUT, build_smart_alerts

        item, wh, t = world["item"], world["wh"], world["t"]
        _usage(item.id, wh.id, t.id, qty_per_day=5)              # 50 وحدة في 10 أيام
        # رصيد دون مخزون الأمان ← خطر نفاد (حرج)
        _exec("receiving", item_id=item.id, warehouse_id=wh.id, qty=3, tenant_id=t.id, unit_cost=2)
        payload = build_smart_alerts(t.id)
        stockout = [a for a in payload["alerts"] if a["kind"] == KIND_STOCKOUT]
        assert len(stockout) == 1 and stockout[0]["severity"] == "critical"
        assert "خطر نفاد" in stockout[0]["title"]
        assert "المتاح 3" in stockout[0]["message"]
        assert stockout[0]["metrics"]["purchase_qty"] > 0
        assert payload["summary"]["by_kind"][KIND_STOCKOUT] == 1

        # رصيد فوق مخزون الأمان لكن دون نقطة الطلب (22.14) ← تحذير فقط
        _exec("receiving", item_id=item.id, warehouse_id=wh.id, qty=10, tenant_id=t.id, unit_cost=2)
        payload = build_smart_alerts(t.id)
        stockout = [a for a in payload["alerts"] if a["kind"] == KIND_STOCKOUT]
        assert len(stockout) == 1 and stockout[0]["severity"] == "warning"
        assert "دون نقطة إعادة الطلب" in stockout[0]["title"]
        assert "المتاح 13" in stockout[0]["message"]

    def test_no_usage_uses_min_quantity(self, db, world):
        from modules.alerts.services.smart_alerts import KIND_STOCKOUT, build_smart_alerts
        from modules.inventory.models.inventory_model import InventoryItem

        item, wh, t = world["item"], world["wh"], world["t"]
        _exec("receiving", item_id=item.id, warehouse_id=wh.id, qty=2, tenant_id=t.id, unit_cost=1)
        InventoryItem.query.filter_by(item_id=item.id, tenant_id=t.id).one().min_quantity = 10
        db.session.commit()
        payload = build_smart_alerts(t.id)
        alert = next(a for a in payload["alerts"] if a["kind"] == KIND_STOCKOUT)
        assert "الحد الأدنى" in alert["message"]
        assert alert["severity"] == "warning"

    def test_slow_turnover_and_dead_stock(self, db, world):
        from modules.alerts.services.smart_alerts import KIND_SLOW, build_smart_alerts
        from modules.inventory.models.stock_movement_model import StockMovement

        item, wh, t = world["item"], world["wh"], world["t"]
        _exec("receiving", item_id=item.id, warehouse_id=wh.id, qty=5, tenant_id=t.id, unit_cost=3)
        # آخر حركة قبل 100 يوم
        StockMovement.query.update({"created_at": datetime.utcnow() - timedelta(days=100)}, synchronize_session="fetch")
        db.session.commit()
        payload = build_smart_alerts(t.id)
        slow = [a for a in payload["alerts"] if a["kind"] == KIND_SLOW]
        assert len(slow) == 1 and slow[0]["severity"] == "warning"
        assert "بطء دوران" in slow[0]["title"]
        assert slow[0]["metrics"]["value"] == pytest.approx(15.0)

        StockMovement.query.update({"created_at": datetime.utcnow() - timedelta(days=200)}, synchronize_session="fetch")
        db.session.commit()
        slow = [a for a in build_smart_alerts(t.id)["alerts"] if a["kind"] == KIND_SLOW]
        assert slow[0]["severity"] == "critical"
        assert "راكد" in slow[0]["title"]

    def test_expiry_from_item_date_and_from_shelf_life(self, db, world):
        from modules.alerts.services.smart_alerts import KIND_EXPIRY, build_smart_alerts

        item, wh, t = world["item"], world["wh"], world["t"]
        today = datetime.utcnow().date()
        item.expiry_date = today + timedelta(days=10)
        item2 = make_item(db, t.id, name="لبن", code="AL-2")
        item2.shelf_life_days = 7
        db.session.commit()

        _exec("receiving", item_id=item.id, warehouse_id=wh.id, qty=4, tenant_id=t.id, unit_cost=1)
        _exec("receiving", item_id=item2.id, warehouse_id=wh.id, qty=6, tenant_id=t.id, unit_cost=1)

        payload = build_smart_alerts(t.id, today=today)
        expiry = [a for a in payload["alerts"] if a["kind"] == KIND_EXPIRY]
        assert len(expiry) == 2
        assert all(a["severity"] == "warning" for a in expiry)
        assert any("بعد 10 يومًا" in a["message"] for a in expiry)
        assert any("بعد 7 أيام" in a["message"] or "بعد 7 يوم" in a["message"] for a in expiry)

        # منتهي: أمس
        item.expiry_date = today - timedelta(days=1)
        db.session.commit()
        expired = [a for a in build_smart_alerts(t.id, today=today)["alerts"]
                   if a["kind"] == KIND_EXPIRY and a["item_id"] == item.id]
        assert expired[0]["severity"] == "critical"
        assert "انتهت الصلاحية" in expired[0]["message"]

        # بعيد عن الانتهاء: لا تنبيه
        item.expiry_date = today + timedelta(days=90)
        db.session.commit()
        assert not [a for a in build_smart_alerts(t.id, today=today)["alerts"]
                    if a["kind"] == KIND_EXPIRY and a["item_id"] == item.id]

    def test_ledger_mismatch_alert(self, db, world):
        from modules.alerts.services.smart_alerts import KIND_LEDGER, build_smart_alerts
        from modules.inventory.models.inventory_model import InventoryItem

        item, wh, t = world["item"], world["wh"], world["t"]
        _exec("receiving", item_id=item.id, warehouse_id=wh.id, qty=10, tenant_id=t.id, unit_cost=4)
        InventoryItem.query.filter_by(item_id=item.id, tenant_id=t.id).one().on_hand = 3
        db.session.commit()
        payload = build_smart_alerts(t.id)
        ledger = [a for a in payload["alerts"] if a["kind"] == KIND_LEDGER]
        assert len(ledger) == 1 and ledger[0]["severity"] == "critical"
        assert "اختلاف دفتر" in ledger[0]["title"]
        assert ledger[0]["metrics"]["qty_difference"] == pytest.approx(-7)
        # اختلاف الدفتر أولًا في الترتيب
        assert payload["alerts"][0]["kind"] == KIND_LEDGER

    def test_limit_and_summary(self, db, world):
        from modules.alerts.services.smart_alerts import build_smart_alerts

        from modules.inventory.models.stock_movement_model import StockMovement

        item, wh, t = world["item"], world["wh"], world["t"]
        for idx in range(5):
            other = make_item(db, t.id, name=f"راكد {idx}", code=f"DEAD-{idx}")
            _exec("receiving", item_id=other.id, warehouse_id=wh.id, qty=1, tenant_id=t.id, unit_cost=1)
        StockMovement.query.update({"created_at": datetime.utcnow() - timedelta(days=200)}, synchronize_session="fetch")
        db.session.commit()
        payload = build_smart_alerts(t.id, limit=2)
        assert len(payload["alerts"]) == 2
        assert payload["summary"]["total"] == 5
        assert payload["summary"]["hidden"] == 3

    def test_requires_tenant(self, db, world):
        from modules.alerts.services.smart_alerts import build_smart_alerts

        with pytest.raises(ValueError):
            build_smart_alerts(None)


# ============================================================
#   2) مفردات القطاع
# ============================================================

class TestSectorVocabulary:

    def _tenant(self, db, sector, name):
        t = make_tenant(db, name=name)
        t.sector = sector
        db.session.commit()
        return t

    def test_pharmacy_restaurant_and_general_wording(self, db, world):
        from modules.alerts.services.smart_alerts import KIND_SLOW, build_smart_alerts

        wh = world["wh"]
        expectations = {
            "pharmacy": "الأدوية والمستحضرات",
            "restaurant": "الأطباق والوجبات",
            "general": "الأصناف",
        }
        from modules.inventory.models.stock_movement_model import StockMovement

        for sector, label in expectations.items():
            t = self._tenant(db, sector, f"شركة {sector}")
            item = make_item(db, t.id, name=f"صنف {sector}", code=f"SEC-{sector}")
            _exec("receiving", item_id=item.id, warehouse_id=wh.id, qty=3, tenant_id=t.id, unit_cost=2)
            StockMovement.query.filter(StockMovement.item_id == item.id).update(
                {"created_at": datetime.utcnow() - timedelta(days=200)}, synchronize_session="fetch")
            db.session.commit()
            payload = build_smart_alerts(t.id)
            assert payload["sector"]["code"] == sector
            assert payload["sector"]["items_label"] == label
            slow = [a for a in payload["alerts"] if a["kind"] == KIND_SLOW]
            assert slow, sector
            assert slow[0]["title"].endswith(label)
            assert label not in slow[0]["message"]   # الرسالة تسمّي الصنف والمستودع لا الفئة

    def test_ledger_alert_uses_stock_label(self, db, world):
        from modules.alerts.services.smart_alerts import KIND_LEDGER, build_smart_alerts
        from modules.inventory.models.inventory_model import InventoryItem

        t = self._tenant(db, "pharmacy", "صيدلية النجاح")
        item = make_item(db, t.id, name="دواء", code="PH-1")
        _exec("receiving", item_id=item.id, warehouse_id=world["wh"].id, qty=5, tenant_id=t.id, unit_cost=2)
        InventoryItem.query.filter_by(item_id=item.id, tenant_id=t.id).one().on_hand = 1
        db.session.commit()
        alert = next(a for a in build_smart_alerts(t.id)["alerts"] if a["kind"] == KIND_LEDGER)
        assert "مخزون الأدوية" in alert["title"]


# ============================================================
#   3) العزل والمسار والصفحات
# ============================================================

class TestAlertsIsolationAndPages:

    def test_api_returns_only_own_alerts(self, app, db, client, world):
        from modules.inventory.models.inventory_model import InventoryItem
        from modules.alerts.services.smart_alerts import build_smart_alerts

        other = make_tenant(db, name="شركة أخرى")
        other_user = make_user(db, other.id, username="other_watcher", role_name="Owner",
                               permissions=("inventory.view", "dashboard.view"))
        other_item = make_item(db, other.id, name="صنفهم", code="OTHER-1")
        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=2,
              tenant_id=world["t"].id, unit_cost=1)
        _exec("receiving", item_id=other_item.id, warehouse_id=world["wh"].id, qty=9,
              tenant_id=other.id, unit_cost=1)
        InventoryItem.query.filter_by(item_id=other_item.id).one().on_hand = 1
        InventoryItem.query.filter_by(item_id=world["item"].id).one().min_quantity = 5
        db.session.commit()

        login(client, "watcher@test.local", "Test#12345")
        mine = client.get("/api/alerts/smart")
        assert mine.status_code == 200
        payload = mine.get_json()
        assert payload["ok"] is True
        assert {a["item_name"] for a in payload["alerts"]} == {"صنف مراقب"}

        # المستخدم الثاني عبر سياق طلب حقيقي (كاش flask-login في g مشترك بين عملاء الاختبار)
        from modules.alerts.routes.alerts_routes import _session_tenant_id

        with _request_as(app, other_user, "/api/alerts/smart"):
            assert _session_tenant_id() == other.id
            theirs = build_smart_alerts(_session_tenant_id())
        assert {a["item_name"] for a in theirs["alerts"]} == {"صنفهم"}
        assert any(a["kind"] == "ledger_mismatch" for a in theirs["alerts"])

    def test_api_requires_login_and_permission(self, app, db, client, world):
        assert client.get("/api/alerts/smart").status_code in (302, 401)
        make_user(db, world["t"].id, username="noperm", role_name="Viewer", permissions=("customers.view",))
        login(client, "noperm@test.local", "Test#12345")
        assert client.get("/api/alerts/smart").status_code == 403

    def test_panel_renders_on_dashboard_and_hub(self, app, db, client, world):
        from modules.inventory.models.inventory_model import InventoryItem

        _exec("receiving", item_id=world["item"].id, warehouse_id=world["wh"].id, qty=3,
              tenant_id=world["t"].id, unit_cost=2)
        InventoryItem.query.filter_by(item_id=world["item"].id).one().on_hand = 0
        db.session.commit()
        login(client, "watcher@test.local", "Test#12345")

        dashboard = client.get("/dashboard/")
        assert dashboard.status_code == 200
        html = dashboard.get_data(as_text=True)
        assert "التنبيهات الذكية" in html
        assert "اختلاف دفتر المخزون" in html      # عنوان بمفردات القطاع
        assert "اختلاف الدفتر" in html             # شارة النوع
        assert "smart_alerts.css" in html

        hub = client.get("/inventory-hub/")
        assert hub.status_code == 200
        assert "التنبيهات الذكية" in hub.get_data(as_text=True)
