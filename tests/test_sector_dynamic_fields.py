# -*- coding: utf-8 -*-
"""
المرحلة 3 — النماذج الذكية الديناميكية (PR #4): ذكاء القطاع يحوّل حقول الـ KG
إلى حقول ديناميكية في شاشات العملاء والموردين والأصناف فقط حيث تخصّها.

تتأكد هذه الاختبارات من:
1) التوجيه: قسم صريح في الـ KG أولاً، ثم مجموعات الشخص (عميل) والمنتج (صنف)؛
   الحقول التشغيلية مستبعدة، والأسماء المكرّرة للأعمدة الأساسية مستبعدة،
   وقطاع بلا حقول ذات صلة لا يُغرق النموذج (نتيجة فارغة).
2) الرسم: DynamicRenderer يبثّ فئات UIE وأسماءً مسبوقة وتوقيلًا للنصوص.
3) الشاشات: نقاط ui-profile للكيانات الثلاثة، وتخزين نظيف (مفاتيح مسموحة فقط،
   لا فارغ، دمج بلا فقدان)، وعمود items.dynamic_fields الجديد.
4) القائمة الجانبية: صاحب الشركة يرى الوحدات المفعّلة فقط، ومالك المنصة الكل.
"""
import json

import pytest

from extensions import db
from tests.conftest import make_tenant, make_user
from tests.test_dna_context import (  # noqa: F401
    BUILDER_PASSWORD,
    _found_company,
    _login,
    _make_system_owner,
    _sync_permissions,
)
from tests.test_system_owner_tenant_isolation import _request_as


def _ctx(sector):
    from core.dna.context import SOURCE_DNA_JSON, _build_context

    return _build_context({"sector": sector, "sub_sector": "", "business_model": "",
                           "capabilities": (), "terminology": {}, "source": SOURCE_DNA_JSON})


def _sector_company(db, client, email, sector, capabilities=("inventory",)):
    """تأسيس شركة عبر معالج الـ DNA الحقيقي ثم الدخول كمالكها (كامل الصلاحيات)."""
    _make_system_owner(db)
    _sync_permissions()
    _login(client, "dna.owner@any-domain.io", "Owner#Strong123")
    tenant = _found_company(client, email, sector=sector, capabilities=list(capabilities))
    client.get("/auth/logout")
    assert _login(client, email, BUILDER_PASSWORD).status_code == 302
    from modules.tenants.models.tenant_model import Tenant

    return db.session.get(Tenant, tenant.id)


# ============================================================
# 1) التوجيه
# ============================================================

class TestFieldRouting:
    def test_retail_items_get_product_fields_and_customers_nothing(self):
        from core.dna.sector_fields import fields_for_entity

        ctx = _ctx("retail")
        items = [f["name"] for f in fields_for_entity(ctx, "item")]
        assert "brand" in items and "model" in items and "product_category" in items
        assert "product_name" not in items            # يكرر عمود الاسم
        assert "payment_method" not in items          # حقل تشغيلي (دفع)
        assert fields_for_entity(ctx, "customer") == []  # لا حقول عميل في التجزئة

    def test_suppliers_use_the_explicit_kg_section_without_duplicates(self):
        from core.dna.sector_fields import fields_for_entity

        ctx = _ctx("retail")
        suppliers = [f["name"] for f in fields_for_entity(ctx, "supplier")]
        assert "origin_country" in suppliers and "min_order_qty" in suppliers
        assert "supplier_name" not in suppliers       # يكرر عمود الاسم الأساسي
        assert all(f["group"] == "supplier" for f in fields_for_entity(ctx, "supplier"))

    def test_education_customer_gets_student_subject_fields_only(self):
        from core.dna.sector_fields import fields_for_entity

        ctx = _ctx("education")
        customers = [f["name"] for f in fields_for_entity(ctx, "customer")]
        assert "guardian_name" in customers
        assert "student_name" not in customers and "student_phone" not in customers  # تكرر الاسم/الهاتف
        assert "instructor_name" in [f["name"] for f in fields_for_entity(ctx, "item")]

    def test_sector_without_entity_fields_stays_empty(self):
        from core.dna.sector_fields import fields_for_entity

        ctx = _ctx("healthcare")
        assert fields_for_entity(ctx, "customer") == []
        assert fields_for_entity(ctx, "supplier") == []
        assert fields_for_entity(ctx, "item") == []

    def test_unknown_entity_rejected(self):
        from core.dna.sector_fields import fields_for_entity

        with pytest.raises(ValueError):
            fields_for_entity(_ctx("retail"), "invoice")


# ============================================================
# 2) الرسم
# ============================================================

class TestRenderer:
    def test_entity_form_renders_uie_markup_with_prefixed_names(self):
        from core.dna.sector_fields import build_entity_form

        form = build_entity_form(_ctx("retail"), "item")
        html = form["html"]
        assert 'name="dyn__brand"' in html and 'data-dyn-field="brand"' in html
        assert 'class="uie-field"' in html and 'class="uie-input"' in html
        assert 'class="uie-section-title"' in html
        assert "<script" not in html

    def test_select_options_come_from_the_kg_and_are_escaped(self):
        from core.dna.sector_fields import build_entity_form

        form = build_entity_form(_ctx("retail"), "item")
        assert "<select" in html_of_type(form, "select")
        assert "<option" in html_of_type(form, "select")

    def test_labels_are_escaped(self):
        from core.dynamic.renderer import DynamicRenderer

        html = DynamicRenderer().render_field({"name": "x", "label": "<b>خطير</b>", "type": "text"})
        assert "<b>خطير</b>" not in html and "&lt;b&gt;" in html

    def test_service_modal_renderer_keeps_plain_names(self):
        """نافذة الخدمات تجمع القيم بـ FormData حسب name — بلا بادئة افتراضياً."""
        from core.dynamic.renderer import DynamicRenderer

        html = DynamicRenderer().render_ui({"groups": {"g": ["a"]}, "order": ["g"]},
                                           [{"name": "a", "group": "g", "label": "A"}])
        assert 'name="a"' in html and 'name="dyn__a"' not in html


def html_of_type(form, field_type):
    names = [f["name"] for f in form["fields"] if f["type"] == field_type]
    assert names, f"no {field_type} field"
    return form["html"]


# ============================================================
# 3) الشاشات والتخزين
# ============================================================

class TestEntityScreens:
    def test_customer_ui_profile_endpoint(self, app, db, client):
        _sector_company(db, client, "edu.owner@test.local", "education", capabilities=())
        r = client.get("/customers/api/ui-profile")
        assert r.status_code == 200
        body = r.get_json()
        assert body["ok"] and body["sector"] == "education"
        assert "guardian_name" in {f["name"] for f in body["fields"]}
        assert 'name="dyn__guardian_name"' in body["html"]

    def test_customer_ui_profile_is_empty_for_sector_without_customer_fields(self, app, db, client):
        _sector_company(db, client, "ret.owner@test.local", "retail")
        body = client.get("/customers/api/ui-profile").get_json()
        assert body["count"] == 0 and body["html"] == "" and body["groups"] == []

    def test_customer_ui_profile_requires_login(self, app, db, client):
        assert client.get("/customers/api/ui-profile", follow_redirects=False).status_code == 302

    def test_customer_dynamic_storage_is_clean_and_merge_keeps_legacy(self, app, db, client):
        _sector_company(db, client, "edu2.owner@test.local", "education", capabilities=())
        r = client.post("/customers/api/dynamic/add", json={
            "name": "ولي أمر", "phone": "123",
            "dynamic": {"guardian_name": "  أبو الطالب  ", "student_name": "x",
                        "evil": "<script>alert(1)</script>", "guardian_phone": ""},
        })
        assert r.status_code == 200
        cid = r.get_json()["customer"]["id"]

        from modules.customers.models.customers_model import Customer
        stored = json.loads(db.session.get(Customer, cid).dynamic_fields)
        assert stored == {"guardian_name": "أبو الطالب"}   # مفتاح غريب ومكرر وفارغ أُسقطوا

        # قيمة قديمة لحقق لم يعد يُرسَله النموذج تبقى؛ والفراغ يحذف
        row = db.session.get(Customer, cid)
        row.dynamic_fields = json.dumps({"guardian_name": "أبو الطالب", "legacy_field": "قيمة قديمة"})
        db.session.commit()
        r = client.put(f"/customers/api/update/{cid}", json={"name": "ولي أمر", "dynamic_fields": {"guardian_name": ""}})
        assert r.status_code == 200
        stored = json.loads(db.session.get(Customer, cid).dynamic_fields)
        assert stored == {"legacy_field": "قيمة قديمة"}

    def test_supplier_ui_profile_uses_routed_fields(self, app, db, client):
        _sector_company(db, client, "sup.owner@test.local", "retail")
        body = client.get("/suppliers/api/ui-profile").get_json()
        assert body["ok"] and body["count"] > 0
        assert body["supplier_ui_profile"]["order"] == ["supplier"]
        assert "supplier_name" not in {f["name"] for f in body["fields"]}
        assert "brand" not in {f["name"] for f in body["fields"]}   # حقول المنتج لا تخص المورد
        assert 'name="dyn__origin_country"' in body["html"]

    def test_item_ui_profile_and_storage(self, app, db, client):
        _sector_company(db, client, "itm.owner@test.local", "retail")
        payload = client.get("/items/api/ui-profile").get_json()   # _success يدمج الحمولة في الجذر
        assert payload["ok"] and "brand" in {f["name"] for f in payload["fields"]}

        r = client.post("/items/api/create", json={
            "name": "تي شيرت", "base_price": 10,
            "dynamic_fields": {"brand": "Acme", "evil": "x", "model": ""},
        })
        assert r.status_code == 200, r.get_json()
        from modules.items.models.items_model import Item
        item = Item.query.filter_by(name="تي شيرت").first()
        assert item.dynamic_fields == {"brand": "Acme"}

        r = client.put(f"/items/api/update/{item.id}", json={
            "name": "تي شيرت", "dynamic_fields": {"brand": "", "model": "M-1"},
        })
        assert r.status_code == 200
        assert db.session.get(Item, item.id).dynamic_fields == {"model": "M-1"}

    def test_item_to_dict_exposes_dynamic_fields(self, app, db, client):
        _sector_company(db, client, "itm2.owner@test.local", "retail")
        from modules.items.models.items_model import Item
        from modules.items.services.core.items_service import items_service

        item = Item(name="حذاء", normalized_name="حذاء", code="ITM-DYN", tenant_id=1,
                    dynamic_fields={"brand": "Nike"})
        db.session.add(item)
        db.session.commit()
        assert item.to_dict()["dynamic_fields"] == {"brand": "Nike"}
        assert items_service.to_dict(item)["dynamic_fields"] == {"brand": "Nike"}


# ============================================================
# 4) القائمة الجانبية
# ============================================================

class TestSidebarModuleGating:
    def test_company_owner_sees_only_active_modules(self, app, db, client):
        tenant = _sector_company(db, client, "gate.owner@test.local", "retail", capabilities=())
        tenant.active_modules = ["inventory"]
        db.session.commit()

        html = client.get("/items/").get_data(as_text=True)
        sidebar = html.split('id="sidebar"')[1].split("</aside>")[0]
        assert 'href="/pos' not in sidebar           # وحدة غير مفعّلة تُخفى
        assert "/inventory-hub" in sidebar            # الوحدة المفعّلة تبقى

    def test_system_owner_sees_every_module(self, app, db):
        owner = _make_system_owner(db)
        from flask import render_template_string

        with _request_as(app, owner, "/welcome", with_tenant_key=False):
            assert render_template_string('{{ tenant_has_module("pos") }}') == "True"
            assert render_template_string('{{ tenant_has_module("manufacturing") }}') == "True"

    def test_company_owner_gating_helper_follows_active_modules(self, app, db, client):
        tenant = _sector_company(db, client, "gate2.owner@test.local", "retail", capabilities=())
        tenant.active_modules = ["inventory"]
        db.session.commit()

        from flask import render_template_string
        from rbac.models.users import User

        owner_user = User.query.filter_by(email="gate2.owner@test.local").first()
        with client.session_transaction() as sess:
            state = dict(sess)
        with _request_as(app, owner_user, "/items/", session_state=state):
            assert render_template_string('{{ tenant_has_module("pos") }}') == "False"
            assert render_template_string('{{ tenant_has_module("inventory") }}') == "True"
