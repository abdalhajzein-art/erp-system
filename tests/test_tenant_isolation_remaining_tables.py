# -*- coding: utf-8 -*-
"""
عزل المستأجرين للجداول المتبقية (PR #4 — المرحلة 3):
receiving_headers، receiving_lines، notifications، transactions.

قبل هذا التغيير لم يكن لهذه الجداول عمود tenant_id أصلاً، فلم يكن فلتر العزل
العام يراها. الآن:
  • الصف الجديد يشتق مستأجره تلقائياً عند الإدراج (من أمر الشراء / رأس
    الاستلام / المستلم) في أي سياق — طلب عادي، منطقة مالك النظام، أو خلفية.
  • الصف القديم يُنسب إلى شركته عند الإقلاع (ترقية idempotent) من سجله الأبوي.
  • القراءة تمر بفلتر العزل مثل كل جدول ذي نطاق مستأجر.
"""
import sqlalchemy as sa
import pytest

from extensions import db
from modules.tenants.tenant_isolation_upgrade import upgrade_tenant_isolation_schema
from tests.conftest import make_tenant, make_user
from tests.test_system_owner_access import OWNER_PASSWORD, login, make_system_owner
from tests.test_system_owner_tenant_isolation import _request_as


# ============================================================
#   مصانع: شركتان لكل منهما مورد ومستودع وأمر شراء
# ============================================================

def _make_supplier(db, tenant_id, name):
    from modules.suppliers.models.suppliers_model import Supplier

    s = Supplier(name=name, tenant_id=tenant_id)
    db.session.add(s)
    db.session.flush()
    return s


def _make_warehouse(db, tenant_id, name):
    from modules.warehouses.models.warehouses_model import Warehouse

    w = Warehouse(name=name, tenant_id=tenant_id)
    db.session.add(w)
    db.session.flush()
    return w


def _make_po(db, tenant_id, supplier_id, warehouse_id, number):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

    po = PurchaseOrder(
        tenant_id=tenant_id, supplier_id=supplier_id, warehouse_id=warehouse_id,
        po_number=number, status="draft",
    )
    db.session.add(po)
    db.session.flush()
    return po


@pytest.fixture()
def worlds(db):
    """شركتان: لكل منهما مستخدم ومورد ومستودع وأمر شراء وصنف."""
    from modules.items.models.items_model import Item

    out = {}
    for key, label in (("a", "ألف"), ("b", "باء")):
        t = make_tenant(db, name=f"شركة {label}")
        u = make_user(db, t.id, username=f"user_{key}")
        s = _make_supplier(db, t.id, f"مورد {label}")
        w = _make_warehouse(db, t.id, f"مستودع {label}")
        po = _make_po(db, t.id, s.id, w.id, f"PO-{key.upper()}-1")
        it = Item(name=f"صنف {label}", normalized_name=f"صنف {label}", code=f"ITM-{key}", tenant_id=t.id)
        db.session.add(it)
        db.session.flush()
        out[key] = {"t": t, "u": u, "s": s, "w": w, "po": po, "item": it}
    db.session.commit()
    return out


def _notify(user_id, title):
    from modules.notifications.models.notifications_model import Notification

    n = Notification(user_id=user_id, title=title, message="محتوى", type="info")
    db.session.add(n)
    db.session.flush()
    return n


def _ensure_transactions_table(engine):
    """النموذج الأصلي Transaction لا يُستورد عند الإقلاع (غير مستخدم في النظام)،
    فجدوله قد لا يوجد في قاعدة حديثة — يُنشأ هنا كما في أي قاعدة قديمة تحمله."""
    from modules.transactions.models.transaction_model import Transaction

    Transaction.__table__.create(bind=engine, checkfirst=True)


def _receiving(world, with_line=True):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrderItem
    from modules.receiving.models.receiving_header import ReceivingHeader
    from modules.receiving.models.receiving_line import ReceivingLine

    po_item = PurchaseOrderItem(
        purchase_order_id=world["po"].id, item_id=world["item"].id,
        quantity=10, unit_price=2, total_price=20,
    )
    db.session.add(po_item)
    db.session.flush()
    h = ReceivingHeader(po_id=world["po"].id, supplier_id=world["s"].id,
                        warehouse_id=world["w"].id, status="draft")
    db.session.add(h)
    db.session.flush()
    if with_line:
        db.session.add(ReceivingLine(header_id=h.id, po_item_id=po_item.id,
                                     item_id=world["item"].id, received_qty=5))
        db.session.flush()
    return h


# ============================================================
# 1) الاشتقاق التلقائي عند الإدراج — بلا سياق طلب
# ============================================================

class TestDerivationOnInsert:
    def test_notification_inherits_recipient_tenant(self, app, db, worlds):
        n = _notify(worlds["b"]["u"].id, "إشعار لباء")
        assert n.tenant_id == worlds["b"]["t"].id

    def test_notification_for_system_owner_stays_global(self, app, db, worlds):
        owner = make_system_owner(db)
        assert _notify(owner.id, "إشعار للمالك").tenant_id is None

    def test_receiving_header_and_lines_inherit_po_tenant(self, app, db, worlds):
        h = _receiving(worlds["b"])
        assert h.tenant_id == worlds["b"]["t"].id
        assert {ln.tenant_id for ln in h.lines} == {worlds["b"]["t"].id}

    def test_receiving_created_in_owner_area_gets_company_tenant(self, app, db, worlds):
        """مسار /system-owner خارج خطاف before_flush — الاشتقاق من النموذج يبقى."""
        owner = make_system_owner(db)
        with _request_as(app, owner, "/system-owner/companies", with_tenant_key=False):
            h = _receiving(worlds["a"])
            n = _notify(worlds["a"]["u"].id, "من منطقة المالك")
            assert h.tenant_id == worlds["a"]["t"].id
            assert n.tenant_id == worlds["a"]["t"].id

    def test_transaction_takes_session_tenant(self, app, db, worlds):
        from modules.transactions.models.transaction_model import Transaction

        _ensure_transactions_table(db.get_engine())
        with _request_as(app, worlds["a"]["u"], "/transactions"):
            t = Transaction(amount=10, description="حركة", type="financial")
            db.session.add(t)
            db.session.flush()
            assert t.tenant_id == worlds["a"]["t"].id


# ============================================================
# 2) العزل عبر مسار الطلب
# ============================================================

class TestIsolationOnRead:
    def test_notifications_isolated(self, app, db, worlds):
        from modules.notifications.models.notifications_model import Notification

        _notify(worlds["a"]["u"].id, "إشعار ألف")
        _notify(worlds["b"]["u"].id, "إشعار باء")
        db.session.commit()

        with _request_as(app, worlds["a"]["u"], "/notifications") as g:
            assert g.current_tenant_id == worlds["a"]["t"].id
            assert {n.title for n in Notification.query.all()} == {"إشعار ألف"}
        with _request_as(app, worlds["b"]["u"], "/notifications"):
            assert {n.title for n in Notification.query.all()} == {"إشعار باء"}

    def test_receiving_isolated(self, app, db, worlds):
        from modules.receiving.models.receiving_header import ReceivingHeader
        from modules.receiving.models.receiving_line import ReceivingLine

        _receiving(worlds["a"])
        _receiving(worlds["b"])
        db.session.commit()

        with _request_as(app, worlds["a"]["u"], "/receiving"):
            headers = ReceivingHeader.query.all()
            assert [h.po_id for h in headers] == [worlds["a"]["po"].id]
            assert ReceivingLine.query.count() == 1
            other = ReceivingHeader.query.filter(ReceivingHeader.po_id == worlds["b"]["po"].id).first()
            assert other is None

    def test_transactions_isolated(self, app, db, worlds):
        from modules.transactions.models.transaction_model import Transaction

        _ensure_transactions_table(db.get_engine())
        for key, amount in (("a", 1), ("b", 2)):
            with _request_as(app, worlds[key]["u"], "/transactions"):
                db.session.add(Transaction(amount=amount, description=f"حركة {key}"))
                db.session.commit()

        with _request_as(app, worlds["a"]["u"], "/transactions"):
            assert [t.amount for t in Transaction.query.all()] == [1]


# ============================================================
# 3) ترقية الإقلاع: عمود ناقص + صفوف قديمة
# ============================================================

class TestStartupUpgrade:
    def _drop_scope_columns(self, engine):
        """يحاكي قاعدة قديمة: يحذف العمود والفهرس من الجداول الأربعة (SQLite ≥ 3.35)."""
        with engine.begin() as conn:
            existing = set(sa.inspect(conn).get_table_names())
            for table in ("receiving_headers", "receiving_lines", "notifications", "transactions"):
                if table not in existing:
                    continue
                conn.execute(sa.text(f"DROP INDEX IF EXISTS ix_{table}_tenant_id"))
                conn.execute(sa.text(f"ALTER TABLE {table} DROP COLUMN tenant_id"))

    def _insert_legacy(self, engine, table, **values):
        """إدراج مباشر بلا ORM: يحاكي صفاً كُتب قبل إضافة العمود ( tenant_id = NULL )."""
        with engine.begin() as conn:
            conn.execute(sa.text(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join(':' + k for k in values)})"), values)

    def test_upgrade_adds_missing_columns_and_indexes(self, app, db, worlds):
        engine = db.get_engine()
        _ensure_transactions_table(engine)
        db.session.commit()
        self._drop_scope_columns(engine)
        db.session.expunge_all()

        db.session.commit()  # PostgreSQL: تحرير أقفال القراءة قبل DDL في اتصال آخر
        report = upgrade_tenant_isolation_schema(bind=engine)

        assert set(report["columns_added"]) == {"receiving_headers", "receiving_lines", "notifications", "transactions"}
        inspector = sa.inspect(engine)
        for table in ("receiving_headers", "receiving_lines", "notifications", "transactions"):
            assert "tenant_id" in {c["name"] for c in inspector.get_columns(table)}
            assert f"ix_{table}_tenant_id" in {ix["name"] for ix in inspector.get_indexes(table)}

    def test_legacy_rows_backfilled_from_parents(self, app, db, worlds):
        engine = db.get_engine()
        a, b = worlds["a"], worlds["b"]
        # صفوف قديمة بلا عمود مستأجر: تُكتب مباشرة ثم يُحذف عمود المستأجر مؤقتاً
        db.session.commit()
        self._drop_scope_columns(engine)
        self._insert_legacy(engine, "receiving_headers", po_id=a["po"].id, supplier_id=a["s"].id,
                            warehouse_id=a["w"].id, status="draft", revision_number=0)
        self._insert_legacy(engine, "receiving_headers", po_id=b["po"].id, supplier_id=b["s"].id,
                            warehouse_id=b["w"].id, status="draft", revision_number=0)
        self._insert_legacy(engine, "notifications", user_id=a["u"].id, title="قديم ألف", message="x")
        self._insert_legacy(engine, "notifications", user_id=b["u"].id, title="قديم باء", message="x")
        db.session.expunge_all()

        db.session.commit()  # PostgreSQL: تحرير أقفال القراءة قبل DDL في اتصال آخر
        report = upgrade_tenant_isolation_schema(bind=engine)

        from modules.notifications.models.notifications_model import Notification
        from modules.receiving.models.receiving_header import ReceivingHeader
        db.session.expunge_all()
        assert {n.title: n.tenant_id for n in Notification.query.all()} == {
            "قديم ألف": a["t"].id, "قديم باء": b["t"].id
        }
        assert {h.po_id: h.tenant_id for h in ReceivingHeader.query.all()} == {
            a["po"].id: a["t"].id, b["po"].id: b["t"].id
        }
        assert report["backfilled"]["receiving_headers"] == 2
        assert report["backfilled"]["notifications"] == 2


    def test_receiving_lines_backfilled_from_header(self, app, db, worlds):
        engine = db.get_engine()
        a = worlds["a"]
        from modules.purchase_orders.models.purchase_order_model import PurchaseOrderItem
        po_item = PurchaseOrderItem(purchase_order_id=a["po"].id, item_id=a["item"].id,
                                    quantity=10, unit_price=2, total_price=20)
        db.session.add(po_item)
        db.session.commit()
        ids = {"po": a["po"].id, "supplier": a["s"].id, "warehouse": a["w"].id,
               "item": a["item"].id, "po_item": po_item.id, "tenant": a["t"].id}
        db.session.commit()
        self._drop_scope_columns(engine)
        self._insert_legacy(engine, "receiving_headers", po_id=ids["po"], supplier_id=ids["supplier"],
                            warehouse_id=ids["warehouse"], status="draft", revision_number=0)
        header_id = db.session.execute(sa.text("SELECT id FROM receiving_headers")).scalar()
        self._insert_legacy(engine, "receiving_lines", header_id=header_id, po_item_id=ids["po_item"],
                            item_id=ids["item"], received_qty=3, unit_price=0)
        db.session.expunge_all()

        db.session.commit()  # PostgreSQL: تحرير أقفال القراءة قبل DDL في اتصال آخر
        report = upgrade_tenant_isolation_schema(bind=engine)

        from modules.receiving.models.receiving_line import ReceivingLine
        assert {ln.tenant_id for ln in ReceivingLine.query.all()} == {ids["tenant"]}
        assert report["backfilled"].get("receiving_lines") == 1

    def test_transactions_single_tenant_fallback_and_multi_tenant_stays_null(self, app, db):
        engine = db.get_engine()
        _ensure_transactions_table(engine)
        # قاعدة أحادية الشركة: كل الحركات القديمة تُنسب إليها
        only = make_tenant(db, name="الشركة الوحيدة")
        only_id = only.id
        self._insert_legacy(engine, "transactions", amount=5, description="قديمة")
        db.session.commit()
        self._drop_scope_columns(engine)
        db.session.expunge_all()
        db.session.commit()  # PostgreSQL: تحرير أقفال القراءة قبل DDL في اتصال آخر
        report = upgrade_tenant_isolation_schema(bind=engine)
        assert report["backfilled"].get("transactions") == 1
        tenant_ids = db.session.execute(sa.text("SELECT tenant_id FROM transactions")).scalars().all()
        assert tenant_ids == [only_id]

        # قاعدة متعددة الشركات: لا تخمين — تبقى NULL ويُبلَّغ عنها
        make_tenant(db, name="شركة ثانية")
        db.session.commit()
        self._insert_legacy(engine, "transactions", amount=9, description="أخرى")
        db.session.expunge_all()
        db.session.commit()  # PostgreSQL: تحرير أقفال القراءة قبل DDL في اتصال آخر
        report = upgrade_tenant_isolation_schema(bind=engine)
        assert "transactions" not in report["backfilled"]
        assert report["unresolved"].get("transactions") == 1


    def test_upgrade_is_idempotent(self, app, db, worlds):
        engine = db.get_engine()
        assert upgrade_tenant_isolation_schema(bind=engine)["columns_added"] == []
        db.session.commit()
        second = upgrade_tenant_isolation_schema(bind=engine)
        assert second == {"columns_added": [], "backfilled": {}, "unresolved": {}}
        _receiving(worlds["a"])
        _notify(worlds["a"]["u"].id, "جديد")
        db.session.commit()
        db.session.commit()
        again = upgrade_tenant_isolation_schema(bind=engine)
        assert again["backfilled"] == {} and again["columns_added"] == []


# ============================================================
# 4) مسار HTTP: قائمة إشعارات المستخدم لا تتسرب
# ============================================================

class TestNotificationsOverHttp:
    def test_user_lists_only_own_notifications(self, app, db, client, worlds):
        from rbac.models.roles import Role
        from rbac.models.permissions import Permission
        from rbac.models.rolepermissions import RolePermission
        from rbac.models.userroles import UserRole

        for key in ("a", "b"):
            u = worlds[key]["u"]
            role = Role(name=f"Notifier {key}", tenant_id=worlds[key]["t"].id)
            db.session.add(role)
            db.session.flush()
            perm = Permission.query.filter_by(code="notifications.view").first()
            if perm is None:
                perm = Permission(code="notifications.view", name="notifications.view")
                db.session.add(perm)
                db.session.flush()
            db.session.add(RolePermission(role_id=role.id, permission_id=perm.id))
            db.session.add(UserRole(user_id=u.id, role_id=role.id))
            db.session.commit()

        _notify(worlds["a"]["u"].id, "إشعار ألف")
        _notify(worlds["b"]["u"].id, "إشعار باء")
        db.session.commit()

        login(client, "user_a@test.local", "Test#12345")
        r = client.get("/api/notifications")
        assert r.status_code == 200
        titles = {n["title"] for n in r.get_json()["notifications"]}
        assert titles == {"إشعار ألف"}


# ============================================================
# 5) ترحيل Alembic نفسه (يُنفَّذ عبر Operations على قاعدة الاختبار:
#    SQLite محلياً وPostgreSQL في CI) — upgrade ← downgrade ← upgrade
# ============================================================

def _load_migration():
    import importlib.util
    import os

    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "migrations", "versions", "f2a6c9d41b7e_tenant_id_for_remaining_tables.py")
    spec = importlib.util.spec_from_file_location("migration_f2a6c9d41b7e", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_migration(step):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from extensions import db as _db

    engine = _db.get_engine()
    with engine.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            step()


class TestAlembicMigration:
    def test_migration_up_down_up(self, app, db, worlds):
        migration = _load_migration()
        engine = db.get_engine()
        a = worlds["a"]
        _ensure_transactions_table(engine)
        db.session.commit()
        TestStartupUpgrade()._drop_scope_columns(engine)
        TestStartupUpgrade()._insert_legacy(engine, "notifications", user_id=a["u"].id, title="قديم", message="x")
        db.session.expunge_all()

        db.session.commit()
        _run_migration(migration.upgrade)

        inspector = sa.inspect(engine)
        for table in ("receiving_headers", "receiving_lines", "notifications", "transactions"):
            assert "tenant_id" in {c["name"] for c in inspector.get_columns(table)}, table
            assert f"ix_{table}_tenant_id" in {ix["name"] for ix in inspector.get_indexes(table)}, table
        tenant_id = db.session.execute(sa.text("SELECT tenant_id FROM notifications")).scalar()
        assert tenant_id == a["t"].id

        db.session.commit()
        _run_migration(migration.downgrade)
        inspector = sa.inspect(engine)
        for table in ("receiving_headers", "receiving_lines", "notifications", "transactions"):
            assert "tenant_id" not in {c["name"] for c in inspector.get_columns(table)}, table

        db.session.commit()
        _run_migration(migration.upgrade)
        inspector = sa.inspect(engine)
        assert "tenant_id" in {c["name"] for c in inspector.get_columns("notifications")}
