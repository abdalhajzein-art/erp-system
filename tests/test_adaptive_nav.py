# -*- coding: utf-8 -*-
"""
tests/test_adaptive_nav.py — المرحلة 2: «الواجهة تتنفس القطاع».

قبل هذه المرحلة كانت تسميات القطاع (terminology) تُحسب وتُخزَّن ولا تُعرض أبداً.
تتحكد هذه الاختبارات من:
1) مالك المطعم/الصيدلية/الفندق يرى تسميات قطاعه في القائمة الجانبية وعناوين الصفحات.
2) قطاع general/بلا قطاع يحتفظ بالتسمية الافتراضية (المنتجات، العملاء…).
3) قطاع الخدمات يرى تسمياته.
4) الإنجليزية تحتفظ بالترجمة العامة؛ وتسمية المستأجر تتجاوز تسمية القطاع.
5) كل قطاع من الـ 35 له تسميات، والقراءة لا تُكرّر الاستعلامات (كاش لكل طلب).
"""
from types import SimpleNamespace

from tests.conftest import make_tenant, make_user
from tests.test_dna_context import (  # noqa: F401  (استيراد مساعدات المرحلة 1)
    BUILDER_PASSWORD,
    _found_company,
    _login,
    _make_system_owner,
    _sync_permissions,
)

NAV_KEYS = ("nav.customers", "nav.items", "nav.pos", "nav.inventory_hub",
            "nav.sales_orders", "nav.purchase_orders", "nav.suppliers")


def _sector_company(db, client, email, sector, sub_sector=None,
                    business_model="products", capabilities=("inventory", "pos")):
    """تأسيس شركة عبر معالج الـ DNA الحقيقي ثم الدخول كمالكها (كامل الصلاحيات)."""
    from modules.tenants.models.tenant_model import Tenant

    _make_system_owner(db)
    _sync_permissions()
    _login(client, "dna.owner@any-domain.io", "Owner#Strong123")
    tenant = _found_company(
        client, email, sector=sector, sub_sector=sub_sector,
        business_model=business_model, capabilities=list(capabilities),
    )
    client.get("/auth/logout")
    assert _login(client, email, BUILDER_PASSWORD).status_code == 302
    return db.session.get(Tenant, tenant.id)


def _get(client, path):
    r = client.get(path)
    assert r.status_code == 200, f"{path} -> {r.status_code}"
    return r.get_data(as_text=True)


# ============================================================
#   1) التسميات تتغيّر حسب القطاع
# ============================================================

class TestSectorTerminologyInUi:

    def test_restaurant_company_sees_its_terms_in_sidebar_and_page_titles(self, app, db, client):
        _sector_company(db, client, "restaurant.owner@test.local", "restaurant", "fast_food")

        customers = _get(client, "/customers/")
        # القائمة الجانبية — كانت «المنتجات» و«نقطة البيع (POS)» لكل القطاعات
        assert "الأطباق والوجبات" in customers
        assert "كاشير الطلبات" in customers
        assert "مخزون المطبخ" in customers
        assert "موردو المواد الغذائية" in customers
        assert 'href="/pos/"' in customers                     # pos من وحدات المطعم
        # شارة القطاع في الشريط الجانبي
        assert 'class="sidebar-sector"' in customers and "المطاعم" in customers

        # عناوين الصفحات الأساسية
        assert '<h1 class="uie-title"><span class="uie-icon" data-icon="users"></span> الزبائن</h1>' in customers
        assert "الأطباق والوجبات" in _get(client, "/items/") and "📦" not in _get(client, "/items/")
        assert "موردو المواد الغذائية" in _get(client, "/suppliers/")
        assert "مخزون المطبخ" in _get(client, "/inventory-hub/")
        assert "طلبات المطعم والتوصيل" in _get(client, "/sales-orders/")
        assert "أوامر شراء المواد الغذائية" in _get(client, "/purchase-orders/")
        assert "كاشير الطلبات" in _get(client, "/pos/")
        # التسميات الافتراضية لم تعد حيث للقطاع تسمية خاصة
        assert "المنتجات" not in customers and "الموردون" not in customers

    def test_pharmacy_company_sees_its_terms(self, app, db, client):
        _sector_company(db, client, "pharmacy.owner@test.local", "pharmacy", "community_pharmacy")

        html = _get(client, "/customers/")
        assert "الأدوية والمستحضرات" in html
        assert "كاشير الصيدلية" in html
        assert "المرضى والعملاء" in html
        assert "مخزون الأدوية" in html
        assert 'class="sidebar-sector"' in html and "الصيدلة" in html

    def test_terms_are_the_same_in_sidebar_and_bottom_nav(self, app, db, client):
        _sector_company(db, client, "hotel.owner@test.local", "hospitality", "hotel")
        html = _get(client, "/dashboard/")
        # القائمة الجانبية والتنقل السفلي كلاهما عبر t() — تسمية واحدة للقطاع
        assert html.count("النزلاء") >= 2
        assert "الخدمات والغرف" in html
        assert "العملاء" not in html.split('id="sidebar"')[1].split("</aside>")[0]

    def test_general_tenant_keeps_default_terms_and_has_no_sector_badge(self, app, db, client):
        tenant = make_tenant(db, "شركة عامة")              # بلا قطاع
        make_user(db, tenant.id, username="gen",
                  role_name="مدير", permissions=("dashboard.view", "customers.view", "items.view"))

        assert _login(client, "gen", "Test#12345").status_code == 302
        html = _get(client, "/customers/")
        assert '<h1 class="uie-title"><span class="uie-icon" data-icon="users"></span> العملاء</h1>' in html
        assert "المنتجات" in html                         # التسمية الافتراضية لقطاع general
        assert "الأطباق والوجبات" not in html
        assert 'class="sidebar-sector"' not in html       # لا شارة لقطاع غير معروف

    def test_legacy_tenant_without_stored_terminology_gets_index_terms(self, app, db, client):
        """شركة أُسّست قبل وجود التسميات (عمود terminology = NULL): تسميات قطاعها
        تصلها من sector_index.json دون إعادة تأسيس."""
        tenant = make_tenant(db, "فندق قديم")
        tenant.sector = "hospitality"
        tenant.active_modules = ["items", "inventory", "customers", "suppliers"]
        db.session.commit()
        make_user(db, tenant.id, username="hotel",
                  role_name="مدير", permissions=("dashboard.view", "customers.view", "items.view"))

        assert _login(client, "hotel", "Test#12345").status_code == 302
        html = _get(client, "/items/")
        assert "النزلاء" in html and "الخدمات والغرف" in html
        assert 'class="sidebar-sector"' in html

    def test_tenant_terminology_overrides_the_sector_default(self, app, db, client):
        tenant = _sector_company(db, client, "rest2.owner@test.local", "restaurant", "fast_food")
        tenant.terminology = dict(tenant.terminology or {}, **{"nav.items": "أطباق الشيف"})
        db.session.commit()

        html = _get(client, "/items/")
        assert "أطباق الشيف" in html
        assert "الأطباق والوجبات" not in html.split('id="sidebar"')[1].split("</aside>")[0]

    def test_english_keeps_generic_translations(self, app, db, client):
        _sector_company(db, client, "rest3.owner@test.local", "restaurant", "fast_food")
        assert client.get("/lang/en").status_code in (302, 200)

        html = _get(client, "/items/")
        assert "Products" in html
        assert "الأطباق والوجبات" not in html.split('id="sidebar"')[1].split("</aside>")[0]


# ============================================================
#   2) قطاع الخدمات والقطاع العام: تسميات دون lockout
#      ملاحظة: إخفاء روابط القائمة حسب active_modules (tenant_has_module) معطّل
#      اليوم لخلل سابق في User.is_system_owner (ليس @property) — يُعالج في PR مستقل.
# ============================================================

class TestServicesTerminology:

    def test_services_company_sees_service_terms(self, app, db, client):
        _sector_company(db, client, "svc.owner@test.local", "services",
                        business_model="services", capabilities=())
        html = _get(client, "/customers/")
        assert "الخدمات" in html
        assert "كاشير الخدمات" in html
        badge = html.split('class="sidebar-sector"')[1].split("</div>")[0]
        assert "الخدمات" in badge and "المطاعم" not in badge


# ============================================================
#   3) البيانات: كل قطاع له تسميات، والتأسيس يخزنها من الفهرس
# ============================================================

class TestTerminologyData:

    def test_every_sector_has_terminology_for_every_nav_key(self):
        from core.dna.context import get_sector_context
        from core.dna.sector_profile import load_sector_index

        index = load_sector_index()
        assert len(index) == 35
        for code, meta in index.items():
            terms = meta.get("terminology") or {}
            for key in NAV_KEYS:
                assert isinstance(terms.get(key), str) and terms[key].strip(), (code, key)

            ctx = get_sector_context(SimpleNamespace(
                id=0, sector=code, sub_sector="", dna_json=None,
                settings_json=None, terminology=None, business_model="",
            ))
            for key in NAV_KEYS:
                assert ctx.term(key) == terms[key], (code, key)
            assert ctx.term("nav.unknown_key", "افتراضي") == "افتراضي"

    def test_founder_stores_index_terminology_on_the_tenant(self):
        from modules.system_owner.services.system_owner_service import _derive_dna_profile
        from core.dna.sector_profile import load_sector_index

        index = load_sector_index()
        for code in ("restaurant", "pharmacy", "hospitality", "water_filters", "energy"):
            modules, terminology = _derive_dna_profile({"sector": code})
            assert modules, code                                   # لا قطاع بلا وحدات
            assert terminology == index[code]["terminology"], code


# ============================================================
#   4) دون استعلامات مكررة: كاش واحد لكل طلب
# ============================================================

class TestContextCacheInTemplates:

    def test_sector_context_is_built_once_per_request(self, app, db, client, monkeypatch):
        from core.dna import context as ctx_module

        _sector_company(db, client, "rest5.owner@test.local", "restaurant", "fast_food")

        builds = []
        original = ctx_module._build_context

        def counting(identity):
            builds.append(identity["sector"])
            return original(identity)

        monkeypatch.setattr(ctx_module, "_build_context", counting)
        html = _get(client, "/customers/")
        assert "الأطباق والوجبات" in html
        assert builds == ["restaurant"]                         # مرة واحدة لكل الـ t() والقوالب

    def test_repeated_reads_do_not_repeat_tenant_queries(self, app, db):
        from sqlalchemy import event
        from flask import session
        from core.dna.context import get_sector_context

        tenant = make_tenant(db, "شركة الكاش")
        tenant.sector = "retail"
        db.session.commit()

        statements = []

        def _capture(conn, cursor, statement, params, context, executemany):
            if "FROM tenants" in statement:
                statements.append(statement)

        event.listen(db.engine, "before_cursor_execute", _capture)
        try:
            with app.test_request_context():
                session["current_tenant_id"] = tenant.id
                first = get_sector_context()
                after_first = len(statements)
                for _ in range(5):
                    assert get_sector_context() is first
                assert len(statements) == after_first <= 1     # تحميل واحد ثم كاش
        finally:
            event.remove(db.engine, "before_cursor_execute", _capture)
