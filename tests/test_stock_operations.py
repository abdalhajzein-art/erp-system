# -*- coding: utf-8 -*-
"""
اختبارات محرك المخزون — القلب الحقيقي للنظام
تغطي: الاستلام، الصرف، الحجز، إلغاء الحجز، التحويل، التعديل،
       التصحيح/الجرد، عكس الحركة، وسلامة دفتر الحركات.
"""
import pytest

from tests.conftest import make_tenant, make_warehouse, make_item

from extensions import db
from modules.inventory.models.inventory_model import InventoryItem
from modules.inventory.models.stock_movement_model import StockMovement
from modules.inventory.services.core.operations_coordinator import OperationsCoordinator


# ============================================================
#   تجهيزات مشتركة
# ============================================================

@pytest.fixture()
def world(db):
    """عالم صغير: مستأجر + مستودعان + صنف"""
    tenant = make_tenant(db)
    wh1 = make_warehouse(db, tenant.id, name="المستودع أ")
    wh2 = make_warehouse(db, tenant.id, name="المستودع ب")
    item = make_item(db, tenant.id, name="صنف اختبار المخزون", code="TST-001")
    return {"tenant": tenant, "wh1": wh1, "wh2": wh2, "item": item}


def get_inv(db, item_id, warehouse_id):
    return InventoryItem.query.filter_by(
        item_id=item_id, warehouse_id=warehouse_id
    ).first()


def run(db, operation, **payload):
    """تنفيذ عملية + حفظها (الخدمة لا تحفظ بنفسها — المستدعي هو من يُثبّت)"""
    result = OperationsCoordinator.execute(operation, payload)
    db.session.commit()
    return result


# ============================================================
#   1) الاستلام IN
# ============================================================

class TestReceiving:

    def test_receive_increases_on_hand(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=100, tenant_id=world["tenant"].id)

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 100

    def test_receive_creates_movement_with_before_after(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=50, tenant_id=world["tenant"].id)

        mv = StockMovement.query.filter_by(movement_type="IN").one()
        assert mv.on_hand_before == 0
        assert mv.on_hand_after == 50
        assert mv.quantity == 50

    def test_receive_zero_or_negative_rejected(self, db, world):
        with pytest.raises(ValueError):
            run(db, "receiving",
                item_id=world["item"].id, warehouse_id=world["wh1"].id,
                qty=0, tenant_id=world["tenant"].id)
        with pytest.raises(ValueError):
            run(db, "receiving",
                item_id=world["item"].id, warehouse_id=world["wh1"].id,
                qty=-10, tenant_id=world["tenant"].id)


# ============================================================
#   2) الصرف OUT
# ============================================================

class TestShipment:

    def test_ship_decreases_on_hand(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=100, tenant_id=world["tenant"].id)
        run(db, "shipment",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=30, tenant_id=world["tenant"].id, note="صرف تجريبي")

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 70

    def test_ship_more_than_on_hand_rejected(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=50, tenant_id=world["tenant"].id)

        with pytest.raises(ValueError):
            run(db, "shipment",
                item_id=world["item"].id, warehouse_id=world["wh1"].id,
                qty=80, tenant_id=world["tenant"].id)

        # الرصيد لم يتغير بعد الفشل
        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 50

    def test_ship_consumes_reservation(self, db, world):
        """الحجز ثم الصرف يجب أن يخفض المحجوز والفعلي معاً"""
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=100, tenant_id=world["tenant"].id)
        run(db, "reservation",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=40, tenant_id=world["tenant"].id)
        run(db, "shipment",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=40, tenant_id=world["tenant"].id)

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 60
        assert inv.reserved == 0


# ============================================================
#   3) الحجز وإلغاء الحجز
# ============================================================

class TestReservation:

    def test_reserve_increases_reserved(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=100, tenant_id=world["tenant"].id)
        run(db, "reservation",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=30, tenant_id=world["tenant"].id)

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.reserved == 30
        assert inv.available == 70  # المتاح = الفعلي - المحجوز

    def test_reserve_more_than_available_rejected(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=50, tenant_id=world["tenant"].id)

        with pytest.raises(ValueError):
            run(db, "reservation",
                item_id=world["item"].id, warehouse_id=world["wh1"].id,
                qty=80, tenant_id=world["tenant"].id)

    def test_unreserve_releases(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=100, tenant_id=world["tenant"].id)
        run(db, "reservation",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=30, tenant_id=world["tenant"].id)
        run(db, "unreservation",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=30, tenant_id=world["tenant"].id)

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.reserved == 0
        assert inv.available == 100


# ============================================================
#   4) التحويل بين المستودعات
# ============================================================

class TestTransfer:

    def test_transfer_moves_stock(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=100, tenant_id=world["tenant"].id)
        run(db, "transfer",
            item_id=world["item"].id,
            from_warehouse_id=world["wh1"].id,
            to_warehouse_id=world["wh2"].id,
            qty=40, tenant_id=world["tenant"].id)

        inv1 = get_inv(db, world["item"].id, world["wh1"].id)
        inv2 = get_inv(db, world["item"].id, world["wh2"].id)
        assert inv1.on_hand == 60
        assert inv2.on_hand == 40

        # يجب تسجيل حركتين: خروج من أ ودخول إلى ب
        types = {m.movement_type for m in StockMovement.query.all()}
        assert "TR_OUT" in types and "TR_IN" in types

    def test_transfer_more_than_stock_rejected(self, db, world):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=50, tenant_id=world["tenant"].id)

        with pytest.raises(ValueError):
            run(db, "transfer",
                item_id=world["item"].id,
                from_warehouse_id=world["wh1"].id,
                to_warehouse_id=world["wh2"].id,
                qty=80, tenant_id=world["tenant"].id)


# ============================================================
#   5) التعديل والتصحيح والجرد
# ============================================================

class TestAdjustmentAndCorrection:

    def test_positive_adjustment(self, db, world):
        run(db, "adjustment",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=25, tenant_id=world["tenant"].id)
        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 25

    def test_correction_sets_target_qty(self, db, world):
        """التصحيح: المستدعي يرسل الرصيد الدفتري والرصيد الفعلي معاً"""
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=100, tenant_id=world["tenant"].id)
        # النظام يقول 100، الجرد الفعلي 85 → نقص 15
        run(db, "correction",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            current_qty=100, target_qty=85,
            reason="تلف جزئي مكتشف بالجرد",
            tenant_id=world["tenant"].id)

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 85
        mv = StockMovement.query.filter_by(movement_type="CORR_OUT").one()
        assert mv.quantity == 15

    def test_cycle_count_reads_current_stock_itself(self, db, world):
        """الجرد الدوري: يقرأ الرصيد الحالي بنفسه ويصحح نحو الكمية المعدودة"""
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=60, tenant_id=world["tenant"].id)
        run(db, "cycle_count",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            target_qty=75,  # وجدنا فعلياً 75 (زيادة 15)
            tenant_id=world["tenant"].id)

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 75
        mv = StockMovement.query.filter_by(movement_type="CC_IN").one()
        assert mv.quantity == 15


# ============================================================
#   6) عكس الحركة
# ============================================================

class TestReversal:

    def _receive(self, db, world, qty=100):
        run(db, "receiving",
            item_id=world["item"].id, warehouse_id=world["wh1"].id,
            qty=qty, tenant_id=world["tenant"].id)
        return StockMovement.query.filter_by(movement_type="IN").one()

    def test_reverse_in_decreases_stock(self, db, world):
        mv = self._receive(db, world, qty=100)
        run(db, "reversal",
            movement_id=mv.id, reason="استلام خاطئ",
            tenant_id=world["tenant"].id)

        inv = get_inv(db, world["item"].id, world["wh1"].id)
        assert inv.on_hand == 0

    def test_double_reversal_rejected(self, db, world):
        mv = self._receive(db, world, qty=100)
        run(db, "reversal",
            movement_id=mv.id, reason="أول عكس",
            tenant_id=world["tenant"].id)

        with pytest.raises(ValueError):
            run(db, "reversal",
                movement_id=mv.id, reason="عكس مكرر",
                tenant_id=world["tenant"].id)

    def test_reversal_of_other_tenant_movement_rejected(self, db, world):
        """لا يجوز عكس حركة مستأجر آخر (عبر تمرير tenant_id مختلف)"""
        from tests.conftest import make_tenant as mt
        other = mt(db, name="شركة أخرى")
        mv = self._receive(db, world, qty=100)

        with pytest.raises(ValueError):
            run(db, "reversal",
                movement_id=mv.id, reason="محاولة دخيل",
                tenant_id=other.id)


# ============================================================
#   7) سلامة دفتر الحركات (المحاسبة الرصيدية للمخزون)
# ============================================================

class TestLedgerIntegrity:

    def test_movement_chain_is_consistent(self, db, world):
        """سلسلة before/after يجب أن تكون متصلة ومتطابقة مع الرصيد النهائي"""
        item, wh, tid = world["item"], world["wh1"], world["tenant"].id

        run(db, "receiving", item_id=item.id, warehouse_id=wh.id, qty=100, tenant_id=tid)
        run(db, "shipment", item_id=item.id, warehouse_id=wh.id, qty=30, tenant_id=tid)
        run(db, "receiving", item_id=item.id, warehouse_id=wh.id, qty=50, tenant_id=tid)
        run(db, "adjustment", item_id=item.id, warehouse_id=wh.id, qty=-20, tenant_id=tid)

        movements = StockMovement.query.filter_by(
            item_id=item.id, warehouse_id=wh.id
        ).order_by(StockMovement.created_at, StockMovement.id).all()

        assert len(movements) == 4

        prev_after = None
        for mv in movements:
            if prev_after is not None:
                assert mv.on_hand_before == prev_after, (
                    f"انقطاع في سلسلة الحركات عند #{mv.id}: "
                    f"قبل={mv.on_hand_before} متوقع={prev_after}"
                )
            prev_after = mv.on_hand_after

        inv = get_inv(db, item.id, wh.id)
        assert inv.on_hand == prev_after == 100 - 30 + 50 - 20
