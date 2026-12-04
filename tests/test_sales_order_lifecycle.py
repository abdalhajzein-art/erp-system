# -*- coding: utf-8 -*-
"""
اختبار تكاملي لدورة حياة أمر البيع الكاملة:
إنشاء (draft) ← إرسال (submitted) ← اعتماد (approved + حجز مخزون)
← شحن (shipped + خصم مخزون) — مع التحقق من الرصيد في كل مرحلة.
"""
import pytest

from tests.conftest import make_tenant, make_warehouse, make_item, make_user

from extensions import db
from flask import session
from modules.customers.models.customers_model import Customer
from modules.inventory.models.inventory_model import InventoryItem
from modules.sales_orders.models.sales_orders_model import SalesOrder
from modules.sales_orders.services.sales_orders_service import create_sales_order
from modules.sales_orders.services.workflow_service import (
    submit_sales_order,
    approve_sales_order,
    ship_sales_order,
    SOStatus,
)


# ============================================================
#   تجهيز عالم الاختبار
# ============================================================

@pytest.fixture()
def world(db, app):
    tenant = make_tenant(db)
    wh = make_warehouse(db, tenant.id)
    item = make_item(db, tenant.id, name="لابتوب", code="LP-001")
    customer = Customer(name="عميل تجريبي", phone="0500000000",
                        tenant_id=tenant.id)
    db.session.add(customer)

    user = make_user(db, tenant.id, "بائع")
    db.session.commit()

    return {"app": app, "tenant": tenant, "wh": wh, "item": item,
            "customer": customer, "user": user}


def login_context(world):
    """سياق طلب مع مستخدم مسجل الدخول + مستأجر محدد في الجلسة"""
    return world["app"].test_request_context(
        environ_base={"REMOTE_ADDR": "127.0.0.1"}
    )


def set_session(world):
    from flask_login.utils import _create_identifier
    session["_user_id"] = str(world["user"].id)
    session["_fresh"] = True
    session["_id"] = _create_identifier()  # بصمة الجلسة (session_protection=strong)
    session["current_tenant_id"] = world["tenant"].id


def receive_stock(world, qty):
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
    OperationsCoordinator.execute("receiving", {
        "item_id": world["item"].id,
        "warehouse_id": world["wh"].id,
        "qty": qty,
        "tenant_id": world["tenant"].id,
    })
    db.session.commit()


def inv_of(world):
    return InventoryItem.query.filter_by(
        item_id=world["item"].id,
        warehouse_id=world["wh"].id,
        tenant_id=world["tenant"].id,
    ).first()


def make_order(world, qty=10, price=150.0):
    return create_sales_order({
        "customer_id": world["customer"].id,
        "warehouse_id": world["wh"].id,
        "order_date": "2026-01-15",
        "notes": "اختبار دورة البيع",
        "items": [
            {"item_id": world["item"].id, "quantity": qty, "unit_price": price}
        ],
    })


# ============================================================
#   الدورة الكاملة
# ============================================================

class TestSalesOrderLifecycle:

    def test_full_cycle_create_submit_approve_ship(self, db, world):
        receive_stock(world, 100)

        with login_context(world):
            set_session(world)

            # 1) إنشاء — مسودة
            order_id = make_order(world, qty=10)
            order = db.session.get(SalesOrder, order_id)
            assert order.status == SOStatus.DRAFT.value
            assert order.tenant_id == world["tenant"].id
            assert order.created_by_id == world["user"].id
            assert order.total_amount == 10 * 150.0

            # 2) إرسال للاعتماد
            res = submit_sales_order(order_id)
            assert res["ok"] is True, res
            assert db.session.get(SalesOrder, order_id).status == SOStatus.SUBMITTED.value

            # 3) اعتماد — يجب أن يحجز المخزون (لا خصم بعد)
            res = approve_sales_order(order_id)
            assert res["ok"] is True, res
            order = db.session.get(SalesOrder, order_id)
            assert order.status == SOStatus.APPROVED.value

            inv = inv_of(world)
            assert inv.on_hand == 100      # الرصيد الفعلي لم يُمس
            assert inv.reserved == 10      # محجوز للطلب

            # 4) شحن كامل
            res = ship_sales_order(order_id)
            assert res["ok"] is True, res
            order = db.session.get(SalesOrder, order_id)
            assert order.status == SOStatus.SHIPPED.value
            assert order.items[0].shipped_qty == 10

            inv = inv_of(world)
            assert inv.on_hand == 90       # خصم فعلي
            assert inv.reserved == 0       # الحجز استُهلك

    def test_submit_blocked_when_insufficient_stock(self, db, world):
        receive_stock(world, 5)

        with login_context(world):
            set_session(world)
            order_id = make_order(world, qty=10)  # طلب 10 والمتاح 5

            res = submit_sales_order(order_id)
            assert res["ok"] is False
            assert "المتاحة" in res["error"] or "المتاح" in res["error"]

    def test_ship_requires_approved_status(self, db, world):
        """لا يجوز الشحن قبل الاعتماد"""
        receive_stock(world, 100)

        with login_context(world):
            set_session(world)
            order_id = make_order(world, qty=10)

            # شحن مباشرة من المسودة — مرفوض
            res = ship_sales_order(order_id)
            assert res["ok"] is False

    def test_over_shipment_rejected(self, db, world):
        """لا يجوز شحن كمية أكبر من المتبقي"""
        receive_stock(world, 100)

        with login_context(world):
            set_session(world)
            order_id = make_order(world, qty=10)
            submit_sales_order(order_id)
            approve_sales_order(order_id)

            res = ship_sales_order(order_id, [
                {"item_id": world["item"].id, "qty": 99}
            ])
            assert res["ok"] is False
            assert "أكبر من المتبقي" in res["error"]

            inv = inv_of(world)
            assert inv.on_hand == 100  # لم يُخصم أي شيء

    def test_partial_shipment_then_complete(self, db, world):
        receive_stock(world, 100)

        with login_context(world):
            set_session(world)
            order_id = make_order(world, qty=10)
            submit_sales_order(order_id)
            approve_sales_order(order_id)

            # شحن جزئي: 4 من 10
            res = ship_sales_order(order_id, [
                {"item_id": world["item"].id, "qty": 4}
            ])
            assert res["ok"] is True, res

            order = db.session.get(SalesOrder, order_id)
            assert order.status == SOStatus.PARTIAL.value
            assert order.items[0].shipped_qty == 4
            assert inv_of(world).on_hand == 96

            # إكمال الشحن: الـ 6 المتبقية
            res = ship_sales_order(order_id, [
                {"item_id": world["item"].id, "qty": 6}
            ])
            assert res["ok"] is True, res

            order = db.session.get(SalesOrder, order_id)
            assert order.status == SOStatus.SHIPPED.value
            assert order.items[0].shipped_qty == 10
            inv = inv_of(world)
            assert inv.on_hand == 90
            assert inv.reserved == 0
