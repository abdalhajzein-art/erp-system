# -*- coding: utf-8 -*-
"""
عزل المستأجرين عبر مسار الطلب الحقيقي — إثبات إصلاح User.is_system_owner (PR #3).

الخلل الأمني: كانت User.is_system_owner دالة عادية بلا @property، فكل قراءة
getattr(current_user, "is_system_owner", False) كانت تُعيد كائن الدالة نفسه (truthy)
لكل مستخدم موثّق — فيُعامَل أي مستخدم عادي كمالك نظام في:
  • load_tenant_context       → g.is_system_owner=True و current_tenant_id=None
  • فلتر الـ ORM العام         → يُتخطى فترى عين كل مستأجر بيانات بقية المستأجرين
  • enforce_session_validity  → يُتخطى فلا يُطرد من أُنهيت جلسته أو انتهت صلاحيتها
  • حارس تعليق الشركة          → يُتخطى فتستمر الشركة الموقوفة بالعمل
  • /sse/session              → يُسمح بالاستماع باسم أي مستخدم آخر
وكان الكتاب أثناء الانتحال يُعامَلون كمالك نظام أيضاً فلا يُفلتر عليهم شيء.

اختبارات العزل السابقة (test_tenant_isolation.py) ضبطت g يدوياً بلا مستخدم موثّق،
فلم تمر أبداً عبر load_tenant_context. هنا كل اختبار يمر إما بتسجيل دخول HTTP حقيقي
أو بتنفيذ أنابيب before_request نفسها (app.preprocess_request()) داخل سياق طلب.
"""
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

from tests.conftest import make_tenant, make_user
from tests.test_system_owner_access import OWNER_PASSWORD, login, make_system_owner

USER_PASSWORD = "Test#12345"


# ============================================================
#   مصانع بيانات
# ============================================================

def make_customer(db, tenant_id, name):
    from modules.customers.models.customers_model import Customer

    c = Customer(name=name, tenant_id=tenant_id)
    db.session.add(c)
    db.session.commit()
    return c


@pytest.fixture()
def two_worlds(db):
    """مستأجران، لكل منهما مستخدم بصلاحية عرض العملاء واللوحة وعميل واحد."""
    t1 = make_tenant(db, name="شركة ألف")
    t2 = make_tenant(db, name="شركة باء")
    u1 = make_user(db, t1.id, username="alpha", role_name="Sales Officer",
                   permissions=("customers.view", "dashboard.view"))
    u2 = make_user(db, t2.id, username="beta", role_name="Sales Officer",
                   permissions=("customers.view", "dashboard.view"))
    c1 = make_customer(db, t1.id, "عميل ألف")
    c2 = make_customer(db, t2.id, "عميل باء")
    return {"t1": t1, "t2": t2, "u1": u1, "u2": u2, "c1": c1, "c2": c2}


@pytest.fixture()
def sse_off(app):
    """يعطّل قناة SSE الدائمة داخل الاختبار ويعيد ضبطها بعده (بيئة الاختبار).
    عند التعطيل يردّ /sse/session برسالة OFF واحدة ثم يغلق — قابل للاختبار."""
    original = app.config.get("SSE_ENABLED")
    app.config["SSE_ENABLED"] = False
    yield
    app.config["SSE_ENABLED"] = original


@contextmanager
def _request_as(app, user, path, with_tenant_key=True, session_state=None):
    """ينفّذ أنابيب before_request كما في الطلب الحقيقي لمستخدم موثّق.
    الاستعلامات تُنفَّذ داخل الكتلة (داخل سياق الطلب) وإلا تعطّل الفلتر."""
    from flask import g, session

    with app.test_request_context(path):
        session["_user_id"] = str(user.id)
        if with_tenant_key:
            session["current_tenant_id"] = user.tenant_id
        for key, value in (session_state or {}).items():
            session[key] = value
        # سياق التطبيق مشترك بين طلبات الاختبار الواحد: نحاكي طلباً جديداً تماماً
        # بإفراغ كاش المستخدم (flask-login) وأعلام العزل من الطلب السابق
        g.pop("_login_user", None)
        g.pop("is_system_owner", None)
        g.pop("tenant_context_missing", None)
        app.preprocess_request()
        yield g


# ============================================================
# 1) الخاصية نفسها: قيمة منطقية لا كائن دالة
# ============================================================

class TestIsSystemOwnerProperty:
    def test_is_bool_not_callable(self, db):
        owner = make_system_owner(db)
        assert isinstance(owner.is_system_owner, bool)
        assert owner.is_system_owner is True
        assert callable(owner.is_system_owner) is False

    def test_regular_user_is_not_system_owner(self, db):
        t = make_tenant(db)
        user = make_user(db, t.id, username="plain")
        assert user.is_system_owner is False

    def test_getattr_pattern_used_by_middleware_is_false_for_regular_user(self, db):
        """النمط نفسه المستخدم في app.py و auth_middleware.py."""
        t = make_tenant(db)
        user = make_user(db, t.id, username="plain2")
        assert bool(getattr(user, "is_system_owner", False)) is False

    def test_owner_flag_with_tenant_is_not_system_owner(self, db):
        """دفاع في العمق: is_owner حصري لمن لا ينتمي لشركة (tenant_id=NULL).
        حالة is_owner=True مع شركة هي حالة غير صالحة يرمّمها الإقلاع — وحتى قبل
        الترميم لا تمنح صلاحيات مالك المنصة."""
        from rbac.models.users import User

        t = make_tenant(db)
        user = User(username="halfowner", email="half@test.local",
                    password_hash=generate_password_hash("x#Strong123"),
                    is_owner=True, tenant_id=t.id)
        db.session.add(user)
        db.session.commit()
        assert user.is_system_owner is False


# ============================================================
# 2) أنابيب الطلب: السياق والفلتر لمستخدم عادي / مالك / بلا شركة
# ============================================================

class TestRequestPipelineTenantContext:
    def test_regular_user_request_is_scoped_to_own_tenant(self, app, db, two_worlds):
        from modules.customers.models.customers_model import Customer

        with _request_as(app, two_worlds["u1"], "/customers/api") as g:
            assert bool(getattr(g, "is_system_owner", False)) is False
            assert g.current_tenant_id == two_worlds["t1"].id
            names = {c.name for c in Customer.query.all()}
            assert names == {"عميل ألف"}, f"تسرب بيانات: المستأجر 1 رأى {names}"

    def test_regular_user_without_session_key_falls_back_to_account_tenant(
        self, app, db, two_worlds
    ):
        """الدخول التلقائي بعد التأسيس لا يكتب مفتاح الجلسة — السياق يُشتق من الحساب."""
        with _request_as(app, two_worlds["u1"], "/dashboard/", with_tenant_key=False) as g:
            assert g.current_tenant_id == two_worlds["t1"].id

    def test_session_key_cannot_widen_the_tenant(self, app, db, two_worlds):
        """مفتاح الجلسة ليس مصدراً ثانياً: قيمة مختلفة عن الحساب تُصحَّح للحساب."""
        from flask import session
        from modules.customers.models.customers_model import Customer

        state = {"current_tenant_id": two_worlds["t2"].id, "tenant_id": two_worlds["t2"].id}
        with _request_as(app, two_worlds["u1"], "/customers/api", session_state=state) as g:
            assert g.current_tenant_id == two_worlds["t1"].id
            assert session.get("current_tenant_id") == two_worlds["t1"].id
            assert {c.name for c in Customer.query.all()} == {"عميل ألف"}

    def test_system_owner_request_is_flagged_and_sees_all_tenants(self, app, db, two_worlds):
        from modules.customers.models.customers_model import Customer

        owner = make_system_owner(db)
        with _request_as(app, owner, "/customers/api", with_tenant_key=False) as g:
            assert bool(getattr(g, "is_system_owner", False)) is True
            assert g.current_tenant_id is None
            assert Customer.query.count() == 2

    def test_tenantless_regular_user_sees_no_tenant_data(self, app, db, two_worlds):
        """مستخدم موثّق بلا شركة وليس مالك نظام: مغلق (fail-closed) لا مفتوح."""
        from modules.customers.models.customers_model import Customer

        orphan = make_user(db, None, username="orphan")
        with _request_as(app, orphan, "/customers/api", with_tenant_key=False) as g:
            assert bool(getattr(g, "is_system_owner", False)) is False
            assert g.tenant_context_missing is True
            assert Customer.query.all() == []

    def test_write_into_other_tenant_is_clamped_to_session_tenant(self, app, db, two_worlds):
        """tenant_id يُشتق من الجلسة لا من الكائن: صف جديد بمستأجر آخر يُثبَّت على
        مستأجر الجلسة، وتغيير مستأجر صف قائم إلى شركة أخرى يُردّ."""
        from modules.customers.models.customers_model import Customer

        with _request_as(app, two_worlds["u1"], "/customers/api"):
            planted = Customer(name="عميل مزروع", tenant_id=two_worlds["t2"].id)
            db.session.add(planted)
            db.session.commit()
            row = db.session.get(Customer, planted.id)
            assert row.tenant_id == two_worlds["t1"].id

            own = db.session.get(Customer, two_worlds["c1"].id)
            own.tenant_id = two_worlds["t2"].id
            db.session.commit()
            assert db.session.get(Customer, own.id).tenant_id == two_worlds["t1"].id

    def test_tenantless_regular_user_cannot_write_tenant_rows(self, app, db, two_worlds):
        from modules.customers.models.customers_model import Customer

        orphan = make_user(db, None, username="orphan")
        with _request_as(app, orphan, "/customers/api", with_tenant_key=False):
            planted = Customer(name="عميل يتيم", tenant_id=two_worlds["t2"].id)
            db.session.add(planted)
            db.session.commit()
            # لا يُقبل مستأجر من العميل لمن لا سياق له: يبقى بلا مستأجر (غير مرئي لأي شركة)
            assert db.session.get(Customer, planted.id).tenant_id is None


# ============================================================
# 3) عزل البيانات عبر HTTP لمستخدم عادي
# ============================================================

class TestTenantIsolationOverHttp:
    def test_regular_user_lists_only_own_customers(self, app, db, client, two_worlds):
        assert login(client, "alpha@test.local", USER_PASSWORD).status_code == 302
        r = client.get("/customers/api")
        assert r.status_code == 200
        names = {c["name"] for c in r.get_json()["items"]}
        assert names == {"عميل ألف"}, f"تسرب بيانات: {names}"

    def test_regular_user_cannot_read_other_tenant_customer(self, app, db, client, two_worlds):
        # جلسة الإنتاج تبدأ بـ identity map فارغ: يُفرَّغ كاش الكائنات الذي ملأه
        # الـ fixture حتى يمر البحث بالمفتاح عبر SQL (والفلتر) كما في الطلب الحقيقي
        c1_id, c2_id = two_worlds["c1"].id, two_worlds["c2"].id
        db.session.expunge_all()
        login(client, "alpha@test.local", USER_PASSWORD)
        r = client.get(f"/customers/api/{c2_id}")
        assert r.status_code == 404
        assert client.get(f"/customers/api/{c1_id}").status_code == 200

    def test_other_tenant_user_sees_only_their_customers(self, app, db, client, two_worlds):
        login(client, "beta@test.local", USER_PASSWORD)
        r = client.get("/customers/api")
        assert r.status_code == 200
        names = {c["name"] for c in r.get_json()["items"]}
        assert names == {"عميل باء"}


# ============================================================
# 4) مالك النظام يحتفظ بصلاحياته
# ============================================================

class TestSystemOwnerKeepsPrivileges:
    def test_owner_login_and_pages(self, app, db, client, two_worlds):
        make_system_owner(db)
        r = login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/system-owner/companies")

        r = client.get("/system-owner/companies")
        assert r.status_code == 200
        body = r.data.decode()
        assert "شركة ألف" in body and "شركة باء" in body
        assert client.get("/system-owner/dashboard").status_code == 200

    def test_owner_entering_company_is_scoped_to_that_company(self, app, db, client, two_worlds):
        """أثناء الانتحال يرى المالك شركة الانتحال فقط (السياق النشط) لا كل الشركات."""
        from modules.customers.models.customers_model import Customer

        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        r = client.get(f"/system-owner/companies/{two_worlds['t1'].id}/enter",
                       follow_redirects=False)
        assert r.status_code == 302

        with client.session_transaction() as sess:
            state = dict(sess)
        with _request_as(app, two_worlds["u1"], "/customers/api", session_state=state) as g:
            assert bool(getattr(g, "is_system_owner", False)) is False
            assert g.current_tenant_id == two_worlds["t1"].id
            assert {c.name for c in Customer.query.all()} == {"عميل ألف"}

        r = client.get("/system-owner/exit-impersonation", follow_redirects=False)
        assert r.status_code == 302
        assert client.get("/system-owner/companies").status_code == 200


# ============================================================
# 5) تسجيل الدخول و /sse/session وفرض الجلسة
# ============================================================

class TestLoginAndSessionEndpoints:
    def test_regular_user_login_and_dashboard(self, app, db, client, two_worlds):
        r = login(client, "alpha@test.local", USER_PASSWORD)
        assert r.status_code == 302
        assert r.headers["Location"].rstrip("/").endswith("/welcome")
        assert client.get("/dashboard/").status_code == 200

    def test_sse_session_for_own_user(self, app, db, client, two_worlds, sse_off):
        login(client, "alpha@test.local", USER_PASSWORD)
        r = client.get(f"/sse/session?uid={two_worlds['u1'].id}")
        assert r.status_code == 200
        assert r.mimetype == "text/event-stream"
        assert r.data == b"data: OFF\n\n"

    def test_sse_session_for_other_user_is_forbidden(self, app, db, client, two_worlds, sse_off):
        login(client, "alpha@test.local", USER_PASSWORD)
        r = client.get(f"/sse/session?uid={two_worlds['u2'].id}")
        assert r.status_code == 403

    def test_sse_session_requires_authentication(self, app, client):
        assert client.get("/sse/session?uid=1").status_code == 401

    def test_sse_session_requires_uid(self, app, db, client, two_worlds):
        login(client, "alpha@test.local", USER_PASSWORD)
        assert client.get("/sse/session").status_code == 400

    def test_owner_may_open_stream_for_any_user(self, app, db, client, two_worlds, sse_off):
        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        r = client.get(f"/sse/session?uid={two_worlds['u2'].id}")
        assert r.status_code == 200
        assert r.data == b"data: OFF\n\n"

    def test_forced_out_session_is_enforced(self, app, db, client, two_worlds):
        """قبل الإصلاح كان فحص الجلسة يُتخطى لكل المستخدمين فيبقى المطرود داخل النظام."""
        from rbac.models.sessions import Session

        login(client, "alpha@test.local", USER_PASSWORD)
        row = Session.query.filter_by(user_id=two_worlds["u1"].id).first()
        assert row is not None
        row.force_terminated = True
        db.session.commit()

        r = client.get("/dashboard/", follow_redirects=False)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/session/terminated")

        # صفحة إنهاء الجلسة (القالب الأصلي) عامة وتعرض رسالة واضحة ورابط دخول جديد
        page = client.get("/session/terminated")
        assert page.status_code == 200
        assert "تم إنهاء الجلسة".encode() in page.data
        assert b'href="/auth/login"' in page.data

        # مفاتيح الدخول نُظّفت: الطلب التالي يوجَّه لتسجيل الدخول لا لحلقة إعادة التوجيه
        r = client.get("/dashboard/", follow_redirects=False)
        assert r.status_code == 302
        assert "/auth/login" in r.headers["Location"]

    def test_expired_session_is_enforced(self, app, db, client, two_worlds):
        from rbac.models.sessions import Session

        login(client, "alpha@test.local", USER_PASSWORD)
        row = Session.query.filter_by(user_id=two_worlds["u1"].id).first()
        row.expires_at = datetime.utcnow() - timedelta(minutes=1)
        db.session.commit()

        r = client.get("/dashboard/", follow_redirects=False)
        assert r.status_code == 302
        assert "/auth/login" in r.headers["Location"]

    def test_valid_session_keeps_working(self, app, db, client, two_worlds):
        login(client, "alpha@test.local", USER_PASSWORD)
        assert client.get("/dashboard/").status_code == 200
        assert client.get("/session/ping").get_json() == {"ok": True}

    def test_suspended_company_blocks_its_users(self, app, db, client, two_worlds):
        login(client, "alpha@test.local", USER_PASSWORD)
        two_worlds["t1"].status = "suspended"
        db.session.commit()
        assert client.get("/dashboard/").status_code == 403

    def test_owner_is_not_blocked_by_company_suspension(self, app, db, client, two_worlds):
        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        assert client.get("/system-owner/companies").status_code == 200


# ============================================================
# 6) مستخدم شركة أُنشئ بالباني: دخوله وصلاحياته سليمة بعد التفعيل
# ============================================================

class TestBuilderCompanyOwnerKeepsWorking:
    def test_builder_owner_logs_in_and_reaches_owner_pages(self, app, db, client):
        """مالك شركة أُنشئ بالباني (is_owner=False + دور Owner داخل شركته):
        لا يُعامَل كمالك نظام، ويدخل لوحته وصفحات الإدارة بصلاحياته."""
        from rbac.utils.permission_map import sync_permissions_to_db

        sync_permissions_to_db()  # جدول الصلاحيات يُبنى عند الإقلاع؛ الـ fixture أعاد إنشاء الجداول
        make_system_owner(db)
        login(client, "my.owner@any-domain.io", OWNER_PASSWORD)
        r = client.post("/system-owner/api/company_builder/finalize", json={
            "display_name": "شركة الباني",
            "owner_email": "builder-owner@test.local",
            "owner_password": "Builder#12345",
            "sector": "retail",
            "capabilities": ["inventory"],
        })
        assert r.status_code == 200
        tid = r.get_json()["tenant_id"]

        from rbac.models.users import User
        owner = User.query.filter_by(email="builder-owner@test.local").first()
        assert owner.tenant_id == tid
        assert owner.is_system_owner is False

        client.get("/auth/logout")
        r = login(client, "builder-owner@test.local", "Builder#12345")
        assert r.status_code == 302
        assert r.headers["Location"].rstrip("/").endswith("/welcome")

        assert client.get("/dashboard/").status_code == 200
        assert client.get("/users/").status_code == 200
        assert client.get("/roles/").status_code == 200
        # منطقة مالك المنصة محجوبة عنه
        assert client.get("/system-owner/companies").status_code == 403
