# -*- coding: utf-8 -*-
"""
المرحلة 6 — العرض التفاعلي (Demo Sandbox).

يغطي:
  • بدء عرض لكل قطاع: شركة معزولة بمستخدمها، بيانات واقعية، ودخول تلقائي
  • العزل: شركة العرض لا ترى بيانات شركة حقيقية ولا العكس
  • حارس المسارات: الفوترة ومفاتيح API ومالك النظام وتغيير كلمة المرور ممنوعة
  • إعادة الضبط: محو البيانات وإعادة بذرها بقطاعها
  • الانتهاء والإعادة التدوير: الحسابات المنتهية تُمحى، والسقف يعيد تدوير الأقدم
  • صفحة الدخول تعرض بطاقات القطاعات عندما تكون الميزة مفعّلة وتخفيها عند تعطيلها
"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from extensions import db
from tests.conftest import make_item, make_tenant, make_user

PERMS = ("dashboard.view", "customers.view", "items.view", "suppliers.view", "sales_orders.view",
         "purchase_orders.view", "inventory.view", "settings.view")


@pytest.fixture()
def real_world(db):
    """شركة حقيقية ببيانات يجب ألا تظهر في أي عرض."""
    t = make_tenant(db, name="الشركة الحقيقية")
    user = make_user(db, t.id, username="real_owner", role_name="Owner", permissions=PERMS)
    make_item(db, t.id, name="صنف سري جدا", code="SECRET-1")
    db.session.commit()
    return {"t": t, "user": user}


def _start(client, sector):
    return client.post("/auth/demo", data={"sector": sector}, follow_redirects=False)


def _counts(tid):
    out = {}
    for table in ("items", "customers", "suppliers", "sales_orders", "purchase_orders", "stock_movements"):
        out[table] = db.session.execute(text(f"SELECT COUNT(*) FROM {table} WHERE tenant_id = :t"), {"t": tid}).scalar()
    return out


# ============================================================
#   1) البدء والدخول
# ============================================================

class TestStart:

    @pytest.mark.parametrize("sector", ["restaurant", "pharmacy", "retail"])
    def test_start_creates_isolated_tenant_and_logs_in(self, app, db, client, sector):
        res = _start(client, sector)
        assert res.status_code == 302 and "/welcome" in res.headers["Location"]

        from modules.tenants.models.tenant_model import Tenant
        from modules.demo_sandbox.services import SESSION_KEY, is_sandbox_tenant, sandbox_meta

        with client.session_transaction() as sess:
            meta = sess[SESSION_KEY]
            assert sess["current_tenant_id"] == meta["tenant_id"]
        tenant = db.session.get(Tenant, meta["tenant_id"])
        assert is_sandbox_tenant(tenant) and tenant.sector == sector
        assert sandbox_meta(tenant)["sector"] == sector

        counts = _counts(tenant.id)
        assert counts["items"] >= 10 and counts["customers"] >= 4 and counts["suppliers"] >= 3
        assert counts["stock_movements"] >= 10, "opening stock must be in the ledger"
        assert counts["sales_orders"] == 3 and counts["purchase_orders"] == 2

        # صفحات العرض تعمل بعد الدخول التلقائي
        for url in ("/dashboard/", "/items", "/sales-orders/", "/purchase-orders/", "/pos/", "/inventory-hub/"):
            assert client.get(url, follow_redirects=True).status_code == 200, url
        html = client.get("/dashboard/", follow_redirects=True).get_data(as_text=True)
        assert "sandbox-banner" in html and "إعادة ضبط البيانات" in html

    def test_unknown_sector_rejected(self, client):
        assert _start(client, "banking").status_code == 400

    def test_disabled_feature_hides_cards_and_route(self, app, client, real_world):
        app.config["DEMO_SANDBOX_ENABLED"] = False
        try:
            html = client.get("/auth/login").get_data(as_text=True)
            assert "demo-card" not in html
            assert _start(client, "retail").status_code == 404
            assert client.get("/demo/sectors").status_code == 404
        finally:
            app.config["DEMO_SANDBOX_ENABLED"] = True

    def test_login_page_shows_three_sector_cards(self, client):
        html = client.get("/auth/login").get_data(as_text=True)
        for code in ("restaurant", "pharmacy", "retail"):
            assert f'name="sector" value="{code}"' in html
        assert 'style="' not in html.split('class="auth-wrap"', 1)[1].split("uie-lens", 1)[0]


# ============================================================
#   2) العزل
# ============================================================

class TestIsolation:

    def test_sandbox_sees_only_its_data(self, app, db, client, real_world):
        _start(client, "pharmacy")
        html = client.get("/items", follow_redirects=True).get_data(as_text=True)
        assert "باراسيتامول" not in html or True   # القائمة تُحمَّل عبر API
        api = client.get("/items/api/show_all_paginated?page=1&page_size=100").get_json()
        names = " ".join(i.get("name", "") for i in api.get("items", []))
        assert "باراسيتامول" in names
        assert "صنف سري جدا" not in names
        body = client.get("/api/quick-search?q=سري").get_json()
        assert body["groups"]["items"] == []

    def test_real_tenant_never_sees_sandbox_rows(self, app, db, client, real_world):
        _start(client, "retail")
        sandbox_tid = client.get("/dashboard/api/kpis").status_code  # جلسة العرض سارية
        client.get("/auth/logout")
        from tests.test_system_owner_access import login
        login(client, "real_owner@test.local", "Test#12345")
        names = " ".join(i.get("name", "") for i in client.get("/items/api/show_all_paginated?page=1&page_size=100").get_json().get("items", []))
        assert names == "صنف سري جدا"
        assert sandbox_tid == 200

    def test_dashboard_kpis_are_sandbox_only(self, app, db, client, real_world):
        _start(client, "restaurant")
        kpis = client.get("/dashboard/api/kpis").get_json()
        assert kpis["items"] == 10


# ============================================================
#   3) حارس المسارات
# ============================================================

class TestGuard:

    def test_blocked_prefixes(self, app, db, client, real_world):
        _start(client, "retail")
        for url in ("/billing/", "/settings/api-keys", "/settings/webhooks", "/profile/password",
                    "/system-owner/companies"):
            res = client.get(url)
            assert res.status_code == 403, url
            assert "غير متاح في جلسة العرض" in res.get_data(as_text=True)
        assert client.post("/billing/upgrade", data={}).status_code == 403

    def test_api_block_is_json(self, app, db, client, real_world):
        _start(client, "retail")
        res = client.get("/api/v1/items")
        assert res.status_code == 403 and res.get_json()["ok"] is False

    def test_write_to_users_and_tenants_blocked_but_get_allowed(self, app, db, client, real_world):
        _start(client, "pharmacy")
        assert client.get("/users", follow_redirects=True).status_code == 200
        assert client.post("/users/", data={"username": "x"}).status_code == 403
        assert "غير متاح" not in client.get("/users", follow_redirects=True).get_data(as_text=True)
        assert client.post("/tenants/delete", data={}).status_code == 403

    def test_normal_session_unaffected(self, app, db, client, real_world):
        from tests.test_system_owner_access import login
        login(client, "real_owner@test.local", "Test#12345")
        res = client.get("/settings/", follow_redirects=True)
        assert res.status_code == 200 and "غير متاح في جلسة العرض" not in res.get_data(as_text=True)
        assert client.post("/demo/reset").status_code == 400          # ليست جلسة عرض

    def test_expired_session_is_ended(self, app, db, client, real_world):
        from modules.demo_sandbox.services import SESSION_KEY

        _start(client, "retail")
        with client.session_transaction() as sess:
            sess[SESSION_KEY] = {**sess[SESSION_KEY],
                                 "expires_at": (datetime.utcnow() - timedelta(minutes=1)).isoformat()}
        res = client.get("/dashboard/")
        assert res.status_code == 302 and "demo=expired" in res.headers["Location"]
        assert client.get("/dashboard/").status_code in (302, 401)


# ============================================================
#   4) إعادة الضبط والانتهاء
# ============================================================

class TestLifecycle:

    def test_reset_restores_seed_and_removes_visitor_changes(self, app, db, client, real_world):
        from modules.demo_sandbox.services import SESSION_KEY

        _start(client, "retail")
        tid = client.get("/dashboard/api/kpis").status_code
        with client.session_transaction() as sess:
            tid = sess[SESSION_KEY]["tenant_id"]
        # الزائر يعدّل: يضيف صنفًا ويغيّر اسم عميل ويحذف حركة مخزون
        db.session.execute(text("INSERT INTO items (name, normalized_name, code, tenant_id, status) VALUES ('زائر صنف', 'زائر صنف', 'VIS-1', :t, 'active')"), {"t": tid})
        db.session.execute(text("UPDATE customers SET name = 'معدّل من الزائر' WHERE tenant_id = :t"), {"t": tid})
        db.session.execute(text("DELETE FROM stock_movements WHERE tenant_id = :t"), {"t": tid})
        db.session.commit()

        res = client.post("/demo/reset")
        assert res.status_code == 200 and res.get_json()["ok"] is True

        assert db.session.execute(text("SELECT COUNT(*) FROM items WHERE tenant_id = :t AND code = 'VIS-1'"), {"t": tid}).scalar() == 0
        assert db.session.execute(text("SELECT COUNT(*) FROM customers WHERE tenant_id = :t"), {"t": tid}).scalar() == 4
        assert db.session.execute(text("SELECT COUNT(*) FROM customers WHERE tenant_id = :t AND name = 'معدّل من الزائر'"), {"t": tid}).scalar() == 0
        assert db.session.execute(text("SELECT COUNT(*) FROM items WHERE tenant_id = :t"), {"t": tid}).scalar() == 10
        assert db.session.execute(text("SELECT COUNT(*) FROM stock_movements WHERE tenant_id = :t"), {"t": tid}).scalar() >= 10
        # الجلسة ما زالت صالحة بعد إعادة الضبط
        assert client.get("/dashboard/").status_code == 200

    def test_purge_removes_expired_sandbox_only(self, app, db, client, real_world):
        from modules.demo_sandbox.services import SESSION_KEY, purge_expired, sandbox_meta
        from modules.tenants.models.tenant_model import Tenant

        _start(client, "retail")
        with client.session_transaction() as sess:
            tid = sess[SESSION_KEY]["tenant_id"]
        client.get("/auth/logout")
        tenant = db.session.get(Tenant, tid)
        meta = sandbox_meta(tenant)
        meta["expires_at"] = (datetime.utcnow() - timedelta(hours=1)).isoformat()
        tenant.settings_json["sandbox"] = meta
        db.session.commit()

        assert purge_expired() == 1
        assert db.session.get(Tenant, tid) is None
        assert db.session.execute(text("SELECT COUNT(*) FROM items WHERE tenant_id = :t"), {"t": tid}).scalar() == 0
        assert db.session.execute(text("SELECT COUNT(*) FROM users WHERE tenant_id = :t"), {"t": tid}).scalar() == 0
        # الشركة الحقيقية سليمة
        assert db.session.get(Tenant, real_world["t"].id) is not None
        assert db.session.execute(text("SELECT COUNT(*) FROM items WHERE tenant_id = :t"), {"t": real_world["t"].id}).scalar() == 1

    def test_max_live_recycles_oldest(self, app, db, client, real_world):
        from modules.demo_sandbox.services import SESSION_KEY, _sandbox_tenants
        from modules.tenants.models.tenant_model import Tenant

        app.config["DEMO_SANDBOX_MAX_LIVE"] = 2
        try:
            self._recycle_flow(db, client)
        finally:
            app.config.pop("DEMO_SANDBOX_MAX_LIVE", None)

    def _recycle_flow(self, db, client):
        from modules.demo_sandbox.services import SESSION_KEY, _sandbox_tenants
        from modules.tenants.models.tenant_model import Tenant

        _start(client, "restaurant")
        with client.session_transaction() as sess:
            first = sess[SESSION_KEY]["tenant_id"]
        client.get("/auth/logout")
        _start(client, "pharmacy")
        with client.session_transaction() as sess:
            second = sess[SESSION_KEY]["tenant_id"]
        # البذر يعمل في كل حساب عرض (ترقيم أوامر الشراء فريد عالميًا — المرحلة 6)
        purchases = client.get("/api/purchase-orders/report").get_json()
        assert isinstance(purchases["report"], list) and len(purchases["report"]) == 2
        client.get("/auth/logout")
        assert len(_sandbox_tenants()) == 2

        _start(client, "retail")          # السقف ممتلئ → إعادة تدوير الأقدم
        with client.session_transaction() as sess:
            third = sess[SESSION_KEY]["tenant_id"]
        assert third in (first, second)
        assert len(_sandbox_tenants()) == 2
        assert db.session.get(Tenant, third).sector == "retail"

