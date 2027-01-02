# -*- coding: utf-8 -*-
"""
المرحلة 5 — البحث السريع والانتقال (Command Palette / Quick Search).

يغطي:
  • التطبيع العربي (أحمد = احمد = آحمد، التاء المربوطة، التشكيل)
  • البحث في العملاء والأصناف والموردين وأوامر البيع/الشراء مع روابط عميقة ?open=<id>
  • العزل: كل شركة ترى سجلاتها فقط، والمستأجر من الجلسة لا من معاملات الطلب
  • الصلاحيات: كل مجموعة نتائج تخضع لصلاحية عرض وحدتها
  • وجود اللوحة (CSS/JS وزر الفتح) في هيكل الصفحات بعد الدخول
"""
import pytest

from extensions import db
from tests.conftest import make_item, make_tenant, make_user, make_warehouse
from tests.test_system_owner_access import login

VIEW_ALL = ("customers.view", "items.view", "suppliers.view", "sales_orders.view", "purchase_orders.view", "dashboard.view")


def _customer(tenant_id, name, phone="", company=None):
    from modules.customers.models.customers_model import Customer

    c = Customer(name=name, phone=phone, company_name=company, tenant_id=tenant_id, status="active")
    db.session.add(c)
    db.session.commit()
    return c


def _supplier(tenant_id, name, phone=""):
    from modules.suppliers.models.suppliers_model import Supplier

    s = Supplier(name=name, phone=phone, tenant_id=tenant_id)
    db.session.add(s)
    db.session.commit()
    return s


def _purchase_order(tenant_id, number, supplier_id, warehouse_id):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

    po = PurchaseOrder(po_number=number, tenant_id=tenant_id, status="draft",
                       supplier_id=supplier_id, warehouse_id=warehouse_id)
    db.session.add(po)
    db.session.commit()
    return po


@pytest.fixture()
def world(db):
    t = make_tenant(db, name="شركة البحث")
    user = make_user(db, t.id, username="searcher", role_name="Owner", permissions=VIEW_ALL)
    db.session.commit()
    return {"t": t, "user": user}


# ============================================================
#   1) التطبيع
# ============================================================

class TestNormalize:

    def test_alef_variants_and_taa(self):
        from modules.quick_search.services import normalize

        assert normalize("أحمد") == normalize("احمد") == normalize("آحمد") == normalize("إحمد")
        assert normalize("شركة") == normalize("شركه")

    def test_diacritics_case_and_spaces(self):
        from modules.quick_search.services import normalize

        assert normalize("  مُحَمَّد  علي ") == normalize("محمد علي")
        assert normalize("Dell") == normalize("dell")
        assert normalize(None) == ""


# ============================================================
#   2) الخدمة
# ============================================================

class TestService:

    def test_short_query_returns_nothing(self, world):
        from modules.quick_search.services import quick_search

        payload = quick_search(world["t"].id, "a")
        assert all(rows == [] for rows in payload["groups"].values())

    def test_customers_by_name_phone_and_company(self, world):
        from modules.quick_search.services import quick_search

        t = world["t"]
        _customer(t.id, "أحمد السعيد", phone="0944123456")
        _customer(t.id, "ليلى حداد", company="شركة النور")
        _customer(t.id, "سامر قاسم")

        by_name = quick_search(t.id, "احمد")["groups"]["customers"]       # تطبيع أ→ا
        assert [c["title"] for c in by_name] == ["أحمد السعيد"]
        assert by_name[0]["url"] == "/customers?open=%d" % by_name[0]["id"]

        assert [c["title"] for c in quick_search(t.id, "0944")["groups"]["customers"]] == ["أحمد السعيد"]
        assert [c["title"] for c in quick_search(t.id, "النور")["groups"]["customers"]] == ["ليلى حداد"]
        assert quick_search(t.id, "غير موجود")["groups"]["customers"] == []

    def test_items_by_name_and_code(self, world):
        from modules.quick_search.services import quick_search

        t = world["t"]
        make_item(db, t.id, name="لابتوب Dell", code="ITM-DELL-1")
        make_item(db, t.id, name="طابعة HP", code="ITM-HP-9")

        names = sorted(i["title"] for i in quick_search(t.id, "dell")["groups"]["items"])
        assert names == ["لابتوب Dell"]
        codes = [i["title"] for i in quick_search(t.id, "ITM-HP")["groups"]["items"]]
        assert codes == ["طابعة HP"]
        assert quick_search(t.id, "it")["groups"]["items"][0]["url"].startswith("/items?open=")

    def test_suppliers_and_orders(self, world):
        from modules.quick_search.services import quick_search

        t = world["t"]
        sup = _supplier(t.id, "مؤسسة التوريدات", phone="0911")
        wh = make_warehouse(db, t.id, "مستودع البحث")
        _purchase_order(t.id, "PO-2027-15", sup.id, wh.id)

        assert [s["title"] for s in quick_search(t.id, "توريدات")["groups"]["suppliers"]] == ["مؤسسة التوريدات"]
        pos = quick_search(t.id, "PO-2027")["groups"]["purchase_orders"]
        assert [p["title"] for p in pos] == ["PO-2027-15"]
        assert pos[0]["url"] == "/purchase-orders/?open=%d" % pos[0]["id"]

    def test_sales_orders_only_by_numeric_id(self, world):
        from modules.quick_search.services import quick_search

        payload = quick_search(world["t"].id, "أمر")
        assert payload["groups"]["sales_orders"] == []
        assert quick_search(world["t"].id, "12")["groups"]["sales_orders"] == []   # لا يوجد أمر 12

    def test_like_wildcards_are_escaped(self, world):
        from modules.quick_search.services import quick_search

        _customer(world["t"].id, "عميل عادي")
        assert quick_search(world["t"].id, "%")["groups"]["customers"] == []
        assert quick_search(world["t"].id, "_")["groups"]["customers"] == []

    def test_limit_and_groups_filter(self, world):
        from modules.quick_search.services import MAX_LIMIT, quick_search

        t = world["t"]
        for i in range(12):
            _customer(t.id, f"عميل رقم {i}")
        assert len(quick_search(t.id, "عميل")["groups"]["customers"]) == 6
        assert len(quick_search(t.id, "عميل", limit=3)["groups"]["customers"]) == 3
        assert len(quick_search(t.id, "عميل", limit=999)["groups"]["customers"]) == MAX_LIMIT   # سقف أقصى
        only_items = quick_search(t.id, "عميل", groups=["items"])
        assert set(only_items["groups"]) == {"items"}


# ============================================================
#   3) المسار: الدخول، الصلاحيات، العزل
# ============================================================

class TestApi:

    def test_requires_login(self, client):
        assert client.get("/api/quick-search?q=test").status_code in (302, 401)

    def test_groups_follow_permissions(self, app, db, client, world):
        make_user(db, world["t"].id, username="crm_only", role_name="CRM", permissions=("customers.view",))
        _customer(world["t"].id, "عميل صلاحيات")
        make_item(db, world["t"].id, name="صنف صلاحيات", code="PERM-1")

        login(client, "crm_only@test.local", "Test#12345")
        res = client.get("/api/quick-search?q=صلاحيات")
        assert res.status_code == 200
        body = res.get_json()
        assert body["ok"] is True
        assert set(body["groups"]) == {"customers"}
        assert [c["title"] for c in body["groups"]["customers"]] == ["عميل صلاحيات"]

    def test_tenant_isolation(self, app, db, client, world):
        other = make_tenant(db, name="شركة منافسة")
        make_user(db, other.id, username="rival", role_name="Owner", permissions=VIEW_ALL)
        mine = _customer(world["t"].id, "عميلنا الخاص")
        _customer(other.id, "عميلنا الخاص الآخر")
        make_item(db, world["t"].id, name="صنفنا الخاص", code="MINE-1")
        make_item(db, other.id, name="صنفنا الخاص المنافس", code="OTHER-1")

        login(client, "searcher@test.local", "Test#12345")
        body = client.get("/api/quick-search?q=الخاص").get_json()
        assert [c["id"] for c in body["groups"]["customers"]] == [mine.id]
        assert [i["code"] if "code" in i else i["subtitle"] for i in body["groups"]["items"]] == ["MINE-1"]

        # معامل tenant في الطلب لا يغيّر نطاق الجلسة
        body = client.get(f"/api/quick-search?q=الخاص&tenant_id={other.id}").get_json()
        assert [c["id"] for c in body["groups"]["customers"]] == [mine.id]

    def test_empty_and_long_query(self, client, world):
        login(client, "searcher@test.local", "Test#12345")
        body = client.get("/api/quick-search?q=").get_json()
        assert body["ok"] is True and all(rows == [] for rows in body["groups"].values())
        res = client.get("/api/quick-search?q=" + "x" * 500)
        assert res.status_code == 200

    def test_unknown_route_group_is_not_echoed(self, client, world):
        login(client, "searcher@test.local", "Test#12345")
        body = client.get("/api/quick-search?q=test&groups=secret").get_json()
        assert "secret" not in body["groups"]


# ============================================================
#   4) اللوحة في الهيكل
# ============================================================

class TestPalettePresence:

    def test_shell_assets_and_trigger(self, app, db, client, world):
        login(client, "searcher@test.local", "Test#12345")
        html = client.get("/dashboard/").get_data(as_text=True)
        assert "uie/cmdk.js" in html and "uie/cmdk.css" in html
        assert "data-cmdk-open" in html
        assert "api/quick-search" in client.get("/static/uie/cmdk.js").get_data(as_text=True)

    def test_anonymous_pages_do_not_load_palette(self, client):
        html = client.get("/auth/login").get_data(as_text=True)
        assert "uie/cmdk.js" not in html
