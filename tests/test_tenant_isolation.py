# -*- coding: utf-8 -*-
"""
اختبارات عزل المستأجرين (Multi-Tenant Isolation):
- مرشح ORM العام يجب أن يمنع تسرب بيانات مستأجر إلى آخر
"""
import pytest

from tests.conftest import make_tenant, make_warehouse, make_item

from extensions import db


@pytest.fixture()
def two_worlds(db):
    """مستأجران، لكل واحد مستودع وصنف"""
    t1 = make_tenant(db, name="الشركة الأولى")
    t2 = make_tenant(db, name="الشركة الثانية")
    w1 = make_warehouse(db, t1.id, name="مستودع الشركة الأولى")
    w2 = make_warehouse(db, t2.id, name="مستودع الشركة الثانية")
    i1 = make_item(db, t1.id, name="صنف الشركة الأولى", code="A-001")
    i2 = make_item(db, t2.id, name="صنف الشركة الثانية", code="B-001")
    return {"t1": t1, "t2": t2, "w1": w1, "w2": w2, "i1": i1, "i2": i2}


class TestTenantIsolation:

    def test_items_filter_by_tenant(self, app, db, two_worlds):
        from modules.items.models.items_model import Item

        with app.test_request_context():
            from flask import g
            g.current_tenant_id = two_worlds["t1"].id

            names = {it.name for it in Item.query.all()}
            assert names == {"صنف الشركة الأولى"}, (
                f"تسرب بيانات: مستأجر 1 رأى {names}"
            )

    def test_warehouses_filter_by_tenant(self, app, db, two_worlds):
        from modules.warehouses.models.warehouses_model import Warehouse

        with app.test_request_context():
            from flask import g
            g.current_tenant_id = two_worlds["t2"].id

            names = {w.name for w in Warehouse.query.all()}
            assert names == {"مستودع الشركة الثانية"}

    def test_no_tenant_context_sees_all(self, app, db, two_worlds):
        """بدون سياق مستأجر (مثل مهام الخلفية) لا يتم الفلترة — سلوك مقصود"""
        from modules.items.models.items_model import Item

        with app.app_context():
            assert Item.query.count() == 2

    def test_cannot_touch_other_tenant_stock(self, app, db, two_worlds):
        """عمليات المخزون باسم مستأجر لا تُنشئ أرصدة في حساب مستأجر آخر.

        المرحلة 4 (PR #5): صُعّد السلوك من «تُنشأ باسم المستأجر 2 فلا يراها 1»
        إلى الرفض الصريح — المنسّق يتحقق أن الصنف يخص شركة العملية، فلا تُكتب
        أي حركة ولا أي رصيد لأي من الشركتين.
        """
        import pytest

        from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
        from modules.inventory.models.inventory_model import InventoryItem
        from modules.inventory.models.stock_movement_model import StockMovement

        with app.app_context():
            with pytest.raises(ValueError, match="هذه الشركة"):
                OperationsCoordinator.execute("receiving", {
                    "item_id": two_worlds["i1"].id,       # صنف المستأجر 1
                    "warehouse_id": two_worlds["w1"].id,   # مستودع المستأجر 1
                    "qty": 50,
                    "tenant_id": two_worlds["t2"].id,      # لكن باسم المستأجر 2!
                })
            db.session.rollback()

            assert StockMovement.query.count() == 0
            assert InventoryItem.query.filter_by(item_id=two_worlds["i1"].id).count() == 0
