# -*- coding: utf-8 -*-
"""
المرحلة 4 — القيد المزدوج الصارم وعزل العمليات الجماعية (PR #5).

يغطي:
  • حارس القيود على مستوى الجلسة: رفض غير المتوازن / بسطر واحد / على حساب شركة
    أخرى / بمبلغ سالب — حتى عند الإنشاء المباشر بالـ ORM؛ وتسميم الجلسة
  • الترحيل التلقائي المعزول: مرتجع البيع، مرتجع الشراء، خسارة التلف، مستند
    الاستلام (قيد لكل مستند بقيمته) — idempotent ومتوازن ومحتسب بالتكلفة
  • إصلاح المسارات المعطّلة: ترحيل التلف، إنشاء/تأكيد الاستلام عبر API
  • التحديث والحذف الجماعي (Query.update/delete) بمستأجر الجلسة فقط
"""
import pytest

from extensions import db
from tests.conftest import make_item, make_tenant, make_user, make_warehouse
from tests.test_system_owner_access import login
from tests.test_system_owner_tenant_isolation import _request_as


# ============================================================
#   مصانع
# ============================================================

def _account(tenant_id, code):
    from modules.accounting.models.accounting_models import Account

    return Account.query.filter_by(tenant_id=tenant_id, code=code).first()


def _posted(tenant_id, reference_type, reference_id=None):
    from modules.accounting.models.accounting_models import JournalEntry

    q = JournalEntry.query.filter_by(tenant_id=tenant_id, reference_type=reference_type, status="posted")
    if reference_id is not None:
        q = q.filter_by(reference_id=reference_id)
    return q.all()


def _balanced(entry):
    return abs(entry.total_debit - entry.total_credit) < 0.005 and len([l for l in entry.lines if (l.debit or 0) or (l.credit or 0)]) >= 2


def _supplier(db, tenant_id, name):
    from modules.suppliers.models.suppliers_model import Supplier

    s = Supplier(name=name, tenant_id=tenant_id)
    db.session.add(s)
    db.session.flush()
    return s


def _customer(db, tenant_id, name):
    from modules.customers.models.customers_model import Customer

    c = Customer(name=name, phone="0500000000", tenant_id=tenant_id)
    db.session.add(c)
    db.session.flush()
    return c


def _po(db, tenant_id, supplier, wh, item, qty, price, number):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder, PurchaseOrderItem

    po = PurchaseOrder(tenant_id=tenant_id, supplier_id=supplier.id, warehouse_id=wh.id,
                       po_number=number, status="approved")
    db.session.add(po)
    db.session.flush()
    line = PurchaseOrderItem(purchase_order_id=po.id, item_id=item.id, quantity=qty,
                             unit_price=price, total_price=qty * price)
    db.session.add(line)
    db.session.commit()
    return po


@pytest.fixture()
def world(db):
    from modules.accounting.services.accounting_service import ensure_default_accounts

    t = make_tenant(db, name="شركة القيود")
    other = make_tenant(db, name="شركة أخرى")
    ensure_default_accounts(t.id)
    ensure_default_accounts(other.id)
    wh = make_warehouse(db, t.id, "المستودع")
    item = make_item(db, t.id, name="صنف قيود", code="JE-ITEM-1")
    item.cost_price = 7.0
    user = make_user(db, t.id, username=" accountant".strip(), role_name="Owner",
                     permissions=("inventory.view", "inventory.edit", "stock.edit", "purchase_orders.view",
                                  "purchase_orders.edit", "purchase_orders.receive", "dashboard.view"))
    db.session.commit()
    return {"t": t, "o": other, "wh": wh, "item": item, "user": user}


# ============================================================
#   1) حارس القيود على مستوى الجلسة
# ============================================================

class TestJournalGuard:

    def _entry(self, tenant_id, lines, status="posted"):
        from modules.accounting.models.accounting_models import JournalEntry, JournalEntryLine

        entry = JournalEntry(tenant_id=tenant_id, entry_no=f"GUARD-{tenant_id}-{len(JournalEntry.query.all())}",
                             status=status, source="manual")
        db.session.add(entry)
        db.session.flush()
        for account_id, debit, credit in lines:
            db.session.add(JournalEntryLine(entry_id=entry.id, account_id=account_id, debit=debit, credit=credit))
        return entry

    def test_unbalanced_direct_orm_entry_is_rejected_and_session_poisoned(self, db, world):
        from modules.accounting.services.entry_guard import JournalIntegrityError

        cash, capital = _account(world["t"].id, "1101"), _account(world["t"].id, "3101")
        self._entry(world["t"].id, [(cash.id, 100, 0), (capital.id, 0, 90)])
        with pytest.raises(JournalIntegrityError, match="غير متوازن"):
            db.session.commit()

        # الجلسة مسمومة: التزام آخر بلا rollback يُرفض
        with pytest.raises(JournalIntegrityError, match="rollback"):
            db.session.commit()

        db.session.rollback()
        from modules.accounting.models.accounting_models import JournalEntry

        assert JournalEntry.query.filter(JournalEntry.entry_no.like("GUARD-%")).count() == 0

        # بعد rollback الجلسة تعمل
        self._entry(world["t"].id, [(cash.id, 100, 0), (capital.id, 0, 100)])
        db.session.commit()
        assert JournalEntry.query.filter(JournalEntry.entry_no.like("GUARD-%")).count() == 1

    def test_single_line_entry_rejected(self, db, world):
        from modules.accounting.services.entry_guard import JournalIntegrityError

        cash = _account(world["t"].id, "1101")
        self._entry(world["t"].id, [(cash.id, 100, 0)])
        with pytest.raises(JournalIntegrityError, match="سطرين"):
            db.session.commit()
        db.session.rollback()

    def test_negative_amount_rejected(self, db, world):
        from modules.accounting.services.entry_guard import JournalIntegrityError

        cash, capital = _account(world["t"].id, "1101"), _account(world["t"].id, "3101")
        self._entry(world["t"].id, [(cash.id, 100, 0), (capital.id, 0, -100)])
        with pytest.raises(JournalIntegrityError, match="سالب"):
            db.session.commit()
        db.session.rollback()

    def test_cross_tenant_account_rejected(self, db, world):
        from modules.accounting.services.entry_guard import JournalIntegrityError

        own_cash = _account(world["t"].id, "1101")
        foreign_capital = _account(world["o"].id, "3101")
        self._entry(world["t"].id, [(own_cash.id, 100, 0), (foreign_capital.id, 0, 100)])
        with pytest.raises(JournalIntegrityError, match="شركة أخرى"):
            db.session.commit()
        db.session.rollback()
        from modules.accounting.models.accounting_models import JournalEntry

        assert JournalEntry.query.filter(JournalEntry.entry_no.like("GUARD-%")).count() == 0

    def test_tampering_a_posted_line_is_rejected(self, db, world):
        from modules.accounting.services.accounting_service import create_journal_entry, get_entry
        from modules.accounting.services.entry_guard import JournalIntegrityError

        cash, capital = _account(world["t"].id, "1101"), _account(world["t"].id, "3101")
        entry_id = create_journal_entry(
            data={"tenant_id": world["t"].id, "description": "قيد سليم"},
            lines=[{"account_id": cash.id, "debit": 100, "credit": 0},
                   {"account_id": capital.id, "debit": 0, "credit": 100}],
        )
        get_entry(entry_id).lines[0].debit = 150.0
        with pytest.raises(JournalIntegrityError, match="غير متوازن"):
            db.session.commit()
        db.session.rollback()

    def test_update_entry_rejects_other_tenant_account(self, db, world):
        from modules.accounting.services.accounting_service import (
            create_journal_entry, get_entry, update_journal_entry,
        )

        cash = _account(world["t"].id, "1101")
        foreign = _account(world["o"].id, "3101")
        entry_id = create_journal_entry(
            data={"tenant_id": world["t"].id, "description": "مسودة"},
            lines=[{"account_id": cash.id, "debit": 100, "credit": 0},
                   {"account_id": _account(world["t"].id, "3101").id, "debit": 0, "credit": 100}],
            auto_post=False,
        )
        with pytest.raises(ValueError):
            update_journal_entry(entry_id, {"description": "تعديل"}, [
                {"account_id": cash.id, "debit": 100, "credit": 0},
                {"account_id": foreign.id, "debit": 0, "credit": 100},
            ])
        db.session.rollback()
        assert get_entry(entry_id) is not None

    def test_voucher_and_pos_paths_still_post(self, app, db, client, world):
        """مسارات الإنشاء المباشر (السندات) تعمل مع الحارس — قيد متوازن يُقبل."""
        make_user(db, world["t"].id, username="voucher_clerk", role_name="Accountant",
                  permissions=("accounting.view", "accounting.add", "accounting.post"))
        login(client, "voucher_clerk@test.local", "Test#12345")
        cash = _account(world["t"].id, "1101")
        capital = _account(world["t"].id, "3101")
        resp = client.post("/accounting/vouchers/", data={
            "voucher_type": "receipt", "amount": "250", "entry_date": "",
            "cash_account_id": str(cash.id), "other_account_id": str(capital.id), "description": "سند قبض",
        }, follow_redirects=False)
        assert resp.status_code in (302, 303), resp.status_code
        assert len(_posted(world["t"].id, "receipt")) == 1

        # حساب شركة أخرى في السند ← مرفوض
        foreign = _account(world["o"].id, "3101")
        client.post("/accounting/vouchers/", data={
            "voucher_type": "receipt", "amount": "250", "entry_date": "",
            "cash_account_id": str(cash.id), "other_account_id": str(foreign.id), "description": "تسلل",
        }, follow_redirects=False)
        db.session.rollback()
        assert len(_posted(world["t"].id, "receipt")) == 1

    def test_guards_are_idempotent_on_multiple_app_creations(self, app):
        from modules.accounting.services.entry_guard import install_journal_guard

        assert install_journal_guard() is False


# ============================================================
#   2) الترحيل التلقائي المعزول
# ============================================================

class TestAutoPosting:

    def test_receiving_document_posts_own_value_and_is_idempotent(self, app, db, world):
        from modules.receiving.services.receiving_service import ReceivingService
        from modules.accounting.services.posting_service import post_receiving_journal

        supplier = _supplier(db, world["t"].id, "مورد")
        po = _po(db, world["t"].id, supplier, world["wh"], world["item"], qty=100, price=10, number="PO-R-1")

        with _request_as(app, world["user"], "/api/receiving"):
            header = ReceivingService.create_receiving(po_id=po.id)
            ReceivingService.add_lines(header.id, [{"item_id": world["item"].id, "received_qty": 30, "unit_price": 10}])
            ReceivingService.confirm_receiving(header.id)

        entries = _posted(world["t"].id, "receiving", header.id)
        assert len(entries) == 1
        entry = entries[0]
        assert _balanced(entry)
        # قيمة المستند الفعلي (30 × 10) لا قيمة أمر الشراء كاملة (100 × 10)
        assert entry.total_debit == pytest.approx(300.0)
        debits = {l.account.code: l.debit for l in entry.lines}
        credits = {l.account.code: l.credit for l in entry.lines}
        assert debits["1104"] == pytest.approx(300.0)
        assert credits["2101"] == pytest.approx(300.0)

        # التكلفة دخلت المخزون بالمتوسط المتحرك
        from modules.inventory.models.inventory_model import InventoryItem

        inv = InventoryItem.query.filter_by(item_id=world["item"].id, tenant_id=world["t"].id).first()
        assert inv.avg_unit_cost == pytest.approx(10.0)

        # استلام جزئي ثانٍ: قيد آخر بقيمته — لا تكرار للقيد الأول
        with _request_as(app, world["user"], "/api/receiving"):
            second = ReceivingService.create_receiving(po_id=po.id)
            ReceivingService.add_lines(second.id, [{"item_id": world["item"].id, "received_qty": 20}])
            ReceivingService.confirm_receiving(second.id)
        assert len(_posted(world["t"].id, "receiving")) == 2
        assert _posted(world["t"].id, "receiving", second.id)[0].total_debit == pytest.approx(200.0)

        with _request_as(app, world["user"], "/api/receiving"):
            assert post_receiving_journal(header.id) is None
        assert len(_posted(world["t"].id, "receiving")) == 2
        # الشركة الأخرى لم تُمسّ
        assert _posted(world["o"].id, "receiving") == []

    def test_purchase_receiving_bridge_posts_per_document(self, app, db, world):
        from modules.accounting.services.posting_service import post_purchase_receiving_journal

        supplier = _supplier(db, world["t"].id, "مورد")
        po = _po(db, world["t"].id, supplier, world["wh"], world["item"], qty=50, price=10, number="PO-R-2")
        from modules.receiving.services.receiving_service import ReceivingService

        with _request_as(app, world["user"], "/api/receiving"):
            header = ReceivingService.create_receiving(po_id=po.id)
            ReceivingService.add_lines(header.id, [{"item_id": world["item"].id, "received_qty": 10, "unit_price": 10}])
            ReceivingService.confirm_receiving(header.id)
            assert post_purchase_receiving_journal(po.id) is None   # كل مستنداته مرحّلة بالفعل
        assert len(_posted(world["t"].id, "receiving")) == 1

    def test_purchase_return_posts_at_cost(self, app, db, world):
        from modules.receiving.services.receiving_service import ReceivingService
        from modules.purchase_orders.services.purchase_return_service import PurchaseReturnService

        supplier = _supplier(db, world["t"].id, "مورد")
        po = _po(db, world["t"].id, supplier, world["wh"], world["item"], qty=100, price=8, number="PO-RT-1")
        with _request_as(app, world["user"], "/purchase-orders"):
            header = ReceivingService.create_receiving(po_id=po.id)
            ReceivingService.add_lines(header.id, [{"item_id": world["item"].id, "received_qty": 50, "unit_price": 8}])
            ReceivingService.confirm_receiving(header.id)

            ret = PurchaseReturnService.create_return(po.id, supplier.id, world["wh"].id, reason="تالف")
            PurchaseReturnService.add_lines(ret.id, [{"item_id": world["item"].id, "returned_qty": 10, "unit_price": 8}])
            PurchaseReturnService.confirm_return(ret.id)

        entries = _posted(world["t"].id, "purchase_return", ret.id)
        assert len(entries) == 1 and _balanced(entries[0])
        debits = {l.account.code: l.debit for l in entries[0].lines}
        credits = {l.account.code: l.credit for l in entries[0].lines}
        assert debits["2101"] == pytest.approx(80.0)
        assert credits["1104"] == pytest.approx(80.0)
        # المخزون انخفض بالتكلفة
        from modules.inventory.models.inventory_model import InventoryItem

        inv = InventoryItem.query.filter_by(item_id=world["item"].id, tenant_id=world["t"].id).first()
        assert inv.on_hand == 40 and inv.stock_value == pytest.approx(320.0)

    def test_sales_return_posts_contra_revenue(self, app, db, world):
        from modules.sales_orders.services.sales_orders_service import create_sales_order
        from modules.sales_orders.services.sales_return_service import SalesReturnService
        from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

        customer = _customer(db, world["t"].id, "عميل")
        OperationsCoordinator.apply_in(item_id=world["item"].id, warehouse_id=world["wh"].id, qty=20,
                                       ref_type="manual", ref_id=None, tenant_id=world["t"].id, cost=7)
        db.session.commit()

        with _request_as(app, world["user"], "/sales-orders"):
            so_id = create_sales_order({
                "customer_id": customer.id, "warehouse_id": world["wh"].id, "order_date": "2027-01-02",
                "items": [{"item_id": world["item"].id, "quantity": 5, "unit_price": 20}],
            })
            # دورة البيع حتى الشحن: لا مرتجع إلا عن مبيعات مشحونة
            from modules.sales_orders.services.workflow_service import (
                submit_sales_order, approve_sales_order, ship_sales_order,
            )

            assert submit_sales_order(so_id)["ok"] is True
            assert approve_sales_order(so_id)["ok"] is True
            assert ship_sales_order(so_id)["ok"] is True

            ret = SalesReturnService.create_return(so_id, customer.id, world["wh"].id, reason="إرجاع")
            SalesReturnService.add_lines(ret.id, [{"item_id": world["item"].id, "returned_qty": 2, "unit_price": 20}])
            SalesReturnService.confirm_return(ret.id)

        entries = _posted(world["t"].id, "sales_return", ret.id)
        assert len(entries) == 1 and _balanced(entries[0])
        debits = {l.account.code: l.debit for l in entries[0].lines}
        credits = {l.account.code: l.credit for l in entries[0].lines}
        assert debits["4101"] == pytest.approx(40.0)
        assert credits["1103"] == pytest.approx(40.0)

    def test_damage_loss_posts_at_cost_and_adds_standard_account(self, app, db, world):
        from modules.expiry_damage.models.expiry_damage_model import ExpiryDamage
        from modules.expiry_damage.services.expiry_damage_service import ExpiryDamageService
        from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

        OperationsCoordinator.apply_in(item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
                                       ref_type="manual", ref_id=None, tenant_id=world["t"].id, cost=7)
        db.session.commit()

        obj = ExpiryDamage(item_id=world["item"].id, warehouse_id=world["wh"].id, qty=3,
                           reason="EXPIRY", tenant_id=world["t"].id, status="APPROVED")
        db.session.add(obj)
        db.session.commit()

        with _request_as(app, world["user"], "/api/expiry-damage"):
            posted = ExpiryDamageService().post(obj)

        assert posted.status == "POSTED"
        from modules.inventory.models.inventory_model import InventoryItem

        inv = InventoryItem.query.filter_by(item_id=world["item"].id, tenant_id=world["t"].id).first()
        assert inv.on_hand == 7

        entries = _posted(world["t"].id, "expiry_damage", obj.id)
        assert len(entries) == 1 and _balanced(entries[0])
        debits = {l.account.code: l.debit for l in entries[0].lines}
        credits = {l.account.code: l.credit for l in entries[0].lines}
        assert debits["5104"] == pytest.approx(21.0)    # 3 × 7 تكلفة
        assert credits["1104"] == pytest.approx(21.0)
        assert _account(world["t"].id, "5104") is not None   # أُضيف لدليل قائم

        # إعادة الترحيل لا تكرر
        with _request_as(app, world["user"], "/api/expiry-damage"):
            ExpiryDamageService().post  # الخدمة ترفض الترحيل الثاني
            with pytest.raises(ValueError):
                ExpiryDamageService().post(posted)
        assert len(_posted(world["t"].id, "expiry_damage")) == 1

    def test_damage_api_end_to_end(self, app, db, client, world):
        from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

        OperationsCoordinator.apply_in(item_id=world["item"].id, warehouse_id=world["wh"].id, qty=10,
                                       ref_type="manual", ref_id=None, tenant_id=world["t"].id, cost=7)
        db.session.commit()
        login(client, "accountant@test.local", "Test#12345")
        created = client.post("/api/expiry-damage/", json={
            "item_id": world["item"].id, "warehouse_id": world["wh"].id, "qty": 2, "reason": "DAMAGE",
        })
        assert created.status_code == 201, created.get_json()
        obj_id = created.get_json()["id"]
        assert client.post(f"/api/expiry-damage/{obj_id}/approve").status_code == 200
        posted = client.post(f"/api/expiry-damage/{obj_id}/post")
        assert posted.status_code == 200, posted.get_json()
        assert posted.get_json()["status"] == "POSTED"
        assert len(_posted(world["t"].id, "expiry_damage", obj_id)) == 1

    def test_receiving_api_end_to_end(self, app, db, client, world):
        supplier = _supplier(db, world["t"].id, "مورد")
        po = _po(db, world["t"].id, supplier, world["wh"], world["item"], qty=10, price=10, number="PO-API-1")
        login(client, "accountant@test.local", "Test#12345")

        created = client.post("/api/receiving/create", json={"po_id": po.id})
        assert created.status_code == 200, created.get_json()
        receiving_id = created.get_json()["receiving_id"]

        confirmed = client.post(f"/api/receiving/confirm/{receiving_id}",
                                json={"lines": [{"po_item_id": po.items[0].id, "item_id": world["item"].id, "received_qty": 4}]})
        assert confirmed.status_code == 200, confirmed.get_json()
        assert len(_posted(world["t"].id, "receiving", receiving_id)) == 1

        fetched = client.get(f"/api/receiving/{receiving_id}")
        assert fetched.status_code == 200
        assert fetched.get_json()["receiving"]["lines"][0]["received_qty"] == 4

    def test_manual_post_endpoint_supports_new_references(self, app, db, client, world):
        make_user(db, world["t"].id, username="poster", role_name="Accountant", permissions=("accounting.post",))
        login(client, "poster@test.local", "Test#12345")
        resp = client.post("/api/accounting/post/manual", json={"reference_type": "receiving", "reference_id": 999})
        assert resp.status_code == 200
        assert resp.get_json()["created"] is False


# ============================================================
#   3) التحديث والحذف الجماعي بمستأجر الجلسة
# ============================================================

class TestBulkDmlIsolation:

    def _items(self, db, world):
        mine = make_item(db, world["t"].id, name="صنفي", code="BULK-MINE")
        theirs = make_item(db, world["o"].id, name="صنفهم", code="BULK-THEIRS")
        db.session.commit()
        mine_id, theirs_id = mine.id, theirs.id
        return type("Ref", (), {"id": mine_id})(), type("Ref", (), {"id": theirs_id})()

    def test_bulk_update_only_touches_session_tenant(self, app, db, world):
        from modules.items.models.items_model import Item

        mine, theirs = self._items(db, world)
        with _request_as(app, world["user"], "/items"):
            Item.query.filter(Item.id.in_([mine.id, theirs.id])).update({"cost_price": 1.0}, synchronize_session="fetch")
            db.session.commit()
        db.session.expunge_all()
        assert db.session.get(Item, mine.id).cost_price == 1.0
        assert db.session.get(Item, theirs.id).cost_price == 0.0

    def test_bulk_delete_only_touches_session_tenant(self, app, db, world):
        from modules.items.models.items_model import Item

        mine, theirs = self._items(db, world)
        with _request_as(app, world["user"], "/items"):
            Item.query.filter(Item.id.in_([mine.id, theirs.id])).delete(synchronize_session="fetch")
            db.session.commit()
        assert db.session.get(Item, mine.id) is None
        assert db.session.get(Item, theirs.id) is not None

    def test_2_0_style_update_and_delete_are_scoped(self, app, db, world):
        from sqlalchemy import update, delete
        from modules.items.models.items_model import Item

        mine, theirs = self._items(db, world)
        with _request_as(app, world["user"], "/items"):
            db.session.execute(update(Item).values(cost_price=2.0))
            db.session.execute(delete(Item).where(Item.code == "BULK-THEIRS"))
            db.session.commit()
        assert db.session.get(Item, mine.id).cost_price == 2.0
        assert db.session.get(Item, mine.id) is not None
        assert db.session.get(Item, theirs.id) is not None
        assert db.session.get(Item, theirs.id).cost_price == 0.0

    def test_no_request_context_is_unfiltered_and_owner_bypasses(self, app, db, world):
        from modules.items.models.items_model import Item
        from tests.test_system_owner_access import make_system_owner

        mine, theirs = self._items(db, world)
        # خلفية: لا سياق طلب
        Item.query.filter(Item.code == "BULK-THEIRS").update({"cost_price": 5.0}, synchronize_session="fetch")
        db.session.commit()
        assert db.session.get(Item, theirs.id).cost_price == 5.0

        owner = make_system_owner(db)
        with _request_as(app, owner, "/system-owner/companies", with_tenant_key=False):
            Item.query.filter(Item.code == "BULK-MINE").delete(synchronize_session="fetch")
            db.session.commit()
        assert db.session.get(Item, mine.id) is None

    def test_fail_closed_user_cannot_bulk_delete_anything(self, app, db, world):
        from modules.items.models.items_model import Item
        from rbac.models.users import User
        from werkzeug.security import generate_password_hash

        mine, _ = self._items(db, world)
        orphan = User(username="orphan", name="orphan", email="orphan@test.local",
                      password_hash=generate_password_hash("Test#12345"), is_active=True, tenant_id=None)
        db.session.add(orphan)
        db.session.commit()
        with _request_as(app, orphan, "/items"):
            Item.query.filter(Item.code == "BULK-MINE").delete(synchronize_session="fetch")
            db.session.commit()
        assert db.session.get(Item, mine.id) is not None
