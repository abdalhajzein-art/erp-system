# -*- coding: utf-8 -*-
"""
المرحلة 5 — سلامة القوالب المحDocumentoة (لوحة التحكم، نقطة البيع، أوامر البيع/الشراء، الأصناف).

يتحقق من أن الصفحات المحدّثة:
  • بلا أنماط مضمّنة `style=` في القوالب الأساسية وبلوحاتها
  • تستخدم أيقونات النظام (data-icon) لا الإيموجي
  • تحمّل أصول لوحة البحث السريع ومبدّل الوضع وCSS نقطة البيع المنظّم
  • تعرض لوحة التحكم شريحة القطاع بلون تمييز من رموز النظام لمختلف القطاعات
  • تدعم الروابط العميقة ?open=/<id> و?new=1 (نصوص JS للوحدات)
"""
import os
import re

import pytest

from extensions import db
from tests.conftest import make_item, make_tenant, make_user, make_warehouse
from tests.test_system_owner_access import login

EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERMS = ("dashboard.view", "customers.view", "items.view", "suppliers.view", "sales_orders.view",
         "purchase_orders.view", "inventory.view")


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture()
def world(db):
    t = make_tenant(db, name="شركة الواجهة")
    wh = make_warehouse(db, t.id, "المستودع الرئيسي")
    user = make_user(db, t.id, username="ux", role_name="Owner", permissions=PERMS)
    db.session.commit()
    return {"t": t, "wh": wh, "user": user}


def _client_for(client, user):
    login(client, f"{user.username}@test.local", "Test#12345")
    return client


# ============================================================
#   1) مصادر القوالب: لا أنماط مضمّنة ولا إيموجي ولا ألوان ثابتة
# ============================================================

class TestTemplateSources:

    @pytest.mark.parametrize("rel", [
        "modules/dashboard/templates/dashboard/dashboard.html",
        "modules/pos/templates/pos/index.html",
        "modules/pos/templates/pos/receipt.html",
    ])
    def test_core_templates_have_no_inline_styles_or_emoji(self, rel):
        src = _read(rel)
        assert 'style="' not in src and "style='" not in src, rel
        assert not EMOJI_RE.search(src), rel

    def test_dashboard_charts_use_tokens_not_hex(self):
        src = _read("modules/dashboard/static/dashboard_charts.js")
        assert "getComputedStyle" in src and "--accent" in src
        tpl = _read("modules/dashboard/templates/dashboard/dashboard.html")
        assert "data-chart=" in tpl
        assert not re.search(r"backgroundColor:\s*\[", tpl), "chart colors must come from tokens via dashboard_charts.js"

    def test_shell_carries_palette_and_theme_toggle(self):
        base = _read("templates/base.html")
        assert "uie/cmdk.js" in base and "uie/cmdk.css" in base and "uie/theme_toggle.js" in base
        assert "dna-theme" in base
        assert "data-cmdk-open" in _read("templates/components/sidebar.html")
        assert "data-cmdk-open" in _read("templates/components/topbar.html")
        assert "data-theme-toggle" in _read("templates/components/sidebar.html")

    def test_palette_assets_follow_design_rules(self):
        css = _read("static/uie/cmdk.css")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"/\*.*?\*/", "", css, flags=re.S))
        assert "!important" not in css
        pos = _read("static/uie/uie_pos.css")
        assert "!important" not in pos
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"/\*.*?\*/", "", pos, flags=re.S))
        assert "44px" in pos, "touch targets"

    def test_orders_and_items_templates_have_no_emoji(self):
        for rel in ("modules/sales_orders/templates/sales_orders/index.html",
                    "modules/purchase_orders/templates/purchase_orders/index.html",
                    "modules/items/templates/items/index.html",
                    "modules/items/templates/items/modal.html",
                    "modules/items/templates/items/add.html"):
            assert not EMOJI_RE.search(_read(rel)), rel

    def test_deep_link_hooks_exist(self):
        assert 'searchParams.get("open")' in _read("modules/sales_orders/templates/sales_orders/index.html")
        assert 'searchParams.get("open")' in _read("modules/purchase_orders/templates/purchase_orders/index.html")
        assert 'params.get("open")' in _read("modules/customers/static/customers/js/listing.js")
        assert 'params.get("new")' in _read("modules/customers/static/customers/js/listing.js")
        assert 'params.get("open")' in _read("modules/items/static/items/modules/items.main.js")
        assert 'params.get("new")' in _read("modules/items/static/items/modules/items.main.js")
        assert 'params.get("open")' in _read("modules/suppliers/static/suppliers/js/suppliers_listing.js")


# ============================================================
#   2) لوحة التحكم عبر القطاعات
# ============================================================

class TestDashboardAcrossSectors:

    def _dashboard(self, app, db, client, sector):
        t = make_tenant(db, name=f"شركة {sector or 'عام'}")
        t.sector = sector
        db.session.commit()
        user = make_user(db, t.id, username=f"dash_{sector or 'general'}", role_name="Owner", permissions=PERMS)
        db.session.commit()
        make_item(db, t.id, name="صنف لوحة", code=f"DASH-{sector or 'g'}-1")
        _client_for(client, user)
        res = client.get("/dashboard/")
        assert res.status_code == 200
        return res.get_data(as_text=True)

    @pytest.mark.parametrize("sector,accent", [
        ("pharmacy", "sector-accent-"),
        ("restaurant", "sector-accent-"),
        ("general", None),
        (None, None),
    ])
    def test_renders_for_sector(self, app, db, client, sector, accent):
        html = self._dashboard(app, db, client, sector)
        assert 'id="kpi-customers"' in html and 'id="kpi-items"' in html
        assert 'data-chart="ops"' in html and 'data-chart="orders"' in html
        assert "data-cmdk-open" in html
        if sector in ("pharmacy", "restaurant"):
            assert "dx-sector" in html and 'class="dx-sector sector-accent-' in html
        else:
            assert "dx-sector" not in html

    def test_quick_create_shortcuts(self, app, db, client, world):
        _client_for(client, world["user"])
        html = client.get("/dashboard/").get_data(as_text=True)
        assert 'href="/items?new=1"' in html
        assert 'href="/customers?new=1"' in html
        assert 'href="/pos/"' in html and 'href="/purchase-orders/"' in html

    def test_sector_accent_mapping(self):
        from modules.dashboard.routes.dashboard_routes import sector_accent_name

        assert sector_accent_name("#22d3ee") == "cyan"
        assert sector_accent_name("#6366f1") == "indigo"
        assert sector_accent_name("#10b981") == "green"
        assert sector_accent_name("#f43f5e") == "rose"
        assert sector_accent_name("#f59e0b") == "amber"
        assert sector_accent_name("not-a-color") == "cyan"
        assert sector_accent_name(None) == "cyan"


# ============================================================
#   3) الصفحات المحدّثة تُعرض سليمة بعد الدخول
# ============================================================

class TestPagesRender:

    def test_pos_page_uses_organized_css_and_empty_states(self, app, db, client, world):
        _client_for(client, world["user"])
        html = client.get("/pos/").get_data(as_text=True)
        assert "uie/uie_pos.css" in html
        assert "pos-grid-no-results" in html and 'id="pos-cart-empty"' in html
        assert "<style>" not in html
        assert "UIE.notify" in html

    def test_orders_and_items_pages(self, app, db, client, world):
        _client_for(client, world["user"])
        for url in ("/sales-orders/", "/purchase-orders/", "/items", "/customers", "/suppliers"):
            res = client.get(url, follow_redirects=True)
            assert res.status_code == 200, url
            body = res.get_data(as_text=True)
            assert "uie/cmdk.js" in body, url

    def test_receipt_uses_tokens_stylesheet(self, app, db, client, world):
        from modules.pos.models.pos_model import PosSale

        sale = PosSale(receipt_no="R-1", tenant_id=world["t"].id, subtotal=10, total=10, paid=10, change_due=0,
                       payment_method="cash", items_json=[{"name": "صنف", "qty": 1, "price": 10, "total": 10}])
        db.session.add(sale)
        db.session.commit()
        _client_for(client, world["user"])
        html = client.get(f"/pos/receipt/{sale.id}").get_data(as_text=True)
        assert 'data-theme="light"' in html and "uie/pos_receipt.css" in html
        assert 'style="' not in html
