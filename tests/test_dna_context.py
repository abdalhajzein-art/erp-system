# -*- coding: utf-8 -*-
"""
tests/test_dna_context.py — المرحلة 1: «حقيقة واحدة للـ DNA».

تتحقق من:
1) التأسيس يكتب sector / sub_sector / dna_json فعلياً (كانت لا تُكتب بأي مسار).
2) full-profile يُعيد DNA حقيقياً لشركة مؤسَّسة بالمعالج (انحدار D2: كان DNA فارغاً).
3) الشركة القديمة تُحلّ من settings_json، والترميم يملأ أعمدتها مرة واحدة (idempotent).
4) قراءة الموردين موحّدة عبر SectorContext (كانت تقرأ عموداً فارغاً أو قطاعاً غير موجود).
5) الـ 35 قطاعاً تُحلّ كلها، وغير المعروف → "general".
6) الكاش لكل طلب.
7) صفحة بيانات المنشأة تعرض الـ DNA الحقيقي.
"""
import json
from types import SimpleNamespace

from werkzeug.security import generate_password_hash

from extensions import db
from core.dna.context import (
    DEFAULT_SECTOR,
    SOURCE_COLUMN,
    SOURCE_DNA_JSON,
    SOURCE_DEFAULT,
    SOURCE_SETTINGS,
    backfill_dna_columns,
    get_sector_context,
    has_forbidden_keys,
)
from core.dna.sector_profile import load_sector_index
from core.knowledge_engine.loader import load_sector_kg
from tests.conftest import make_tenant

SYSTEM_OWNER_EMAIL = "dna.owner@any-domain.io"
SYSTEM_OWNER_PASSWORD = "Owner#Strong123"
BUILDER_PASSWORD = "Builder#12345"


# ============================================================
#   مساعدات
# ============================================================

def _make_system_owner(db):
    from rbac.models.users import User

    u = User(
        username="dna_sys_owner",
        name="مالك النظام",
        email=SYSTEM_OWNER_EMAIL,
        password_hash=generate_password_hash(SYSTEM_OWNER_PASSWORD),
        is_active=True,
        is_owner=True,
        tenant_id=None,
    )
    db.session.add(u)
    db.session.commit()
    return u


def _login(client, identifier, password):
    return client.post(
        "/auth/login",
        data={"identifier": identifier, "password": password},
        follow_redirects=False,
    )


def _sync_permissions():
    """قاعدة الاختبار تُنشأ فارغة لكل اختبار، فيكون جدول permissions خاوياً ويُنشأ
    دور Owner بلا صلاحيات (403 على كل صفحة محمية). الإقلاع الحقيقي يزامنها؛ نفعل
    المثل هنا حتى يمثّل الاختبار مسار الإنتاج."""
    from rbac.utils.permission_map import sync_permissions_to_db

    sync_permissions_to_db()


def _found_company(client, email, **overrides):
    """تأسيس شركة عبر معالج الـ DNA الحقيقي (نفس ما يرسله المتصفح)."""
    state = {
        "display_name": "مطعم الاختبار",
        "owner_email": email,
        "owner_password": BUILDER_PASSWORD,
        "sector": "restaurant",
        "sub_sector": "fast_food",
        "business_model": "products",
        "capabilities": ["inventory", "pos"],
    }
    state.update(overrides)
    for key in [k for k, v in overrides.items() if v is None]:
        state.pop(key, None)

    r = client.post("/system-owner/api/company_builder/finalize", json=state)
    assert r.status_code == 200, r.get_data(as_text=True)
    from modules.tenants.models.tenant_model import Tenant

    return db.session.get(Tenant, r.get_json()["tenant_id"])


# ============================================================
#   1) التأسيس يكتب الحقيقة
# ============================================================

class TestFoundingWritesDna:

    def test_builder_finalize_writes_sector_columns_and_dna_json(self, app, db, client):
        from modules.tenants.models.tenant_model import Tenant

        _make_system_owner(db)
        _login(client, SYSTEM_OWNER_EMAIL, SYSTEM_OWNER_PASSWORD)

        tenant = _found_company(client, "dna-owner-1@test.local")

        # الأعمدة — لم تكن تُكتب قبل هذا الترميم أبداً
        assert tenant.sector == "restaurant"
        assert tenant.sub_sector == "fast_food"

        # السجل المطبّع: الهوية + ما يشتق منها (لا نسخ من حقول KG)
        dna = tenant.dna_json
        assert dna["schema_version"] == "2.0"
        assert dna["sector"] == "restaurant"
        assert dna["sub_sector"] == "fast_food"
        assert dna["sub_sector_label"] == "وجبات سريعة"
        assert dna["sub_sector_label"] in dna["sub_sector_labels"]
        assert dna["sector_name_ar"] == "المطاعم"
        assert dna["business_model"] == "products"
        assert sorted(dna["capabilities"]) == ["inventory", "pos"]
        assert "pos" in dna["active_modules"] and "items" in dna["active_modules"]
        assert dna["terminology"]["nav.items"] == "الأطباق والوجبات"
        assert dna["invoices"]["billing_model_code"] == "pos"
        assert dna["inventory"]["type_code"] == "warehouse"
        assert "fields" not in dna  # الحقول تُشتق من KG وقت القراءة لا تُنسخ

        # لا بيانات اعتماد في السجل المطبّع
        assert not has_forbidden_keys(dna)
        assert "owner_password" not in json.dumps(dna, ensure_ascii=False)

        # التوافق: حالة المعالج الخام باقية في settings_json (تقرؤها شاشات أخرى)
        assert tenant.settings_json["dna"]["sector"] == "restaurant"
        assert tenant.terminology["nav.items"] == "الأطباق والوجبات"

        # وبقية أعمدة التأسيس كما كانت
        assert tenant.business_path == "restaurant"
        assert tenant.needs_pos is True
        assert Tenant.query.count() == 1

    def test_finalize_without_sector_leaves_dna_columns_null(self, app, db, client):
        """شركة بلا قطاع مختار: لا يُختلق لها قطاع — الأعمدة تبقى NULL."""
        _make_system_owner(db)
        _login(client, SYSTEM_OWNER_EMAIL, SYSTEM_OWNER_PASSWORD)

        tenant = _found_company(
            client, "dna-owner-2@test.local",
            sector=None, sub_sector=None, capabilities=[],
        )

        assert tenant.sector is None
        assert tenant.sub_sector is None
        assert tenant.dna_json is None
        ctx = get_sector_context(tenant)
        assert ctx.code == DEFAULT_SECTOR
        assert ctx.is_resolved is False

    def test_builder_step_uses_unified_loader_and_never_500_on_unknown_sector(
        self, app, db, client
    ):
        """كان محمّل KG المحلي يرمي FileNotFoundError (500) لقطاع غير معروف."""
        _make_system_owner(db)
        _login(client, SYSTEM_OWNER_EMAIL, SYSTEM_OWNER_PASSWORD)

        start = client.post("/system-owner/api/company_builder/step",
                            json={"step": "start", "value": None, "state": {}})
        assert start.status_code == 200
        enabled = sum(1 for v in load_sector_index().values() if v.get("enabled", True))
        assert len(start.get_json()["next_step"]["options"]) == enabled == 35

        known = client.post("/system-owner/api/company_builder/step",
                            json={"step": "sector", "value": "restaurant", "state": {}})
        assert known.status_code == 200
        labels = {o["label"] for o in known.get_json()["next_step"]["options"]}
        assert "وجبات سريعة" in labels

        unknown = client.post("/system-owner/api/company_builder/step",
                               json={"step": "sector", "value": "not_a_sector", "state": {}})
        assert unknown.status_code == 200
        assert unknown.get_json()["next_step"]["options"] == []


# ============================================================
#   2) انحدار D2: full-profile يعيد DNA حقيقياً
# ============================================================

class TestFullProfileRegression:

    def test_full_profile_returns_real_dna_for_wizard_company(self, app, db, client):
        """قبل الترميم: يقرأ tenant.sector (NULL) → DNA فارغ لكل شركة حقيقية."""
        from modules.customers.models.customers_model import Customer

        _make_system_owner(db)
        _sync_permissions()                         # دور Owner يُنشأ بكامل الصلاحيات
        _login(client, SYSTEM_OWNER_EMAIL, SYSTEM_OWNER_PASSWORD)
        tenant = _found_company(client, "dna-owner-3@test.local")

        customer = Customer(name="عميل المطعم", tenant_id=tenant.id)
        db.session.add(customer)
        db.session.commit()

        client.get("/auth/logout")
        assert _login(client, "dna-owner-3@test.local", BUILDER_PASSWORD).status_code == 302

        # full-profile: القلب
        r = client.get(f"/full/customers/{customer.id}/full-profile")
        assert r.status_code == 200, r.get_data(as_text=True)
        body = r.get_json()
        assert body["dna"]["sector"] == "restaurant"          # كان None
        assert body["dna"]["sub_sectors"] == ["fast_food"]
        assert body["kg"]["meta"]["sector"] == "restaurant"
        assert len(body["service_ui_profile"]) >= 1          # كان فارغاً
        assert len(body["operations_profile"]["fields"]) == 3  # مجموعة delivery
        assert body["operations_profile"]["fields"][0]["group"] == "delivery"

        # operations-profile: يغذّي مودال أمر البيع
        ops = client.get(f"/full/customers/{customer.id}/operations-profile")
        assert ops.status_code == 200
        assert len(ops.get_json()["fields"]) == 3

        # ui-profile للعملاء والموردين
        ui = client.get("/customers/api/ui-profile")
        assert ui.status_code == 200 and ui.get_json()["sector"] == "restaurant"
        sup = client.get("/suppliers/api/ui-profile")
        assert sup.status_code == 200
        sup_body = sup.get_json()
        assert sup_body["sector"] == "restaurant"
        # PR #4 (المرحلة 3): بروفايل المورد = قسم supplier_fields الصريح في KG
        # المطاعم فقط (كان يعيد كل حقول الـ KG الـ 28 فيغرق نموذج المورد بحقول
        # الطلب والمطبخ). التكرار المكرر لعمود الاسم يُستبعد.
        from core.knowledge_engine.loader import load_sector_kg
        kg = load_sector_kg("restaurant") or {}
        expected = {f["name"] for f in kg.get("supplier_fields", []) if isinstance(f, dict) and f.get("name")}
        expected.discard("supplier_name")
        assert {f["name"] for f in sup_body["fields"]} == expected
        assert expected and len(expected) < len(kg.get("fields", []))

    def test_full_profile_without_tenant_is_graceful(self, app, db, client):
        """مستخدم بلا مستأجر: كان tenant.sector ينهار (AttributeError) — الآن DNA فارغ."""
        _make_system_owner(db)
        _login(client, SYSTEM_OWNER_EMAIL, SYSTEM_OWNER_PASSWORD)
        tenant = _found_company(client, "dna-owner-4@test.local")
        from modules.customers.models.customers_model import Customer
        customer = Customer(name="عميل", tenant_id=tenant.id)
        db.session.add(customer)
        db.session.commit()

        # مالك النظام (بلا مستأجر) يطلب مسار عميل: لا 500
        r = client.get(f"/full/customers/{customer.id}/full-profile")
        assert r.status_code in (200, 302, 403, 404)


# ============================================================
#   3) الشركة القديمة + الترميم idempotent
# ============================================================

class TestLegacyTenantAndBackfill:

    def test_legacy_tenant_resolves_from_settings_json_then_backfill_fills_columns(
        self, app, db
    ):
        from flask import session
        from modules.tenants.models.tenant_model import Tenant

        tenant = make_tenant(db, "شركة قديمة")           # أعمدة الـ DNA كلها NULL
        tenant.settings_json = {
            "dna": {
                "sector": "Pharmacy",                     # كما خزّنها المعالج
                "sub_sector": "community_pharmacy",
                "business_model": "products",
                "capabilities": ["inventory"],
            },
            "active_modules": ["pos", "items", "inventory"],
            "terminology": {"nav.items": "الأدوية والمستحضرات"},
        }
        db.session.commit()
        assert tenant.sector is None and tenant.dna_json is None

        # 1) القراءة تتراجع إلى settings_json — من دون أي ترميم
        with app.test_request_context():
            session["current_tenant_id"] = tenant.id
            ctx = get_sector_context()
            assert ctx.code == "pharmacy"            # normalized lowercase
            assert ctx.source == SOURCE_SETTINGS and ctx.is_resolved
            assert ctx.sub_sector == "community_pharmacy"
            assert ctx.sub_sector_label == "صيدلية مجتمعية"
            assert ctx.name_ar == load_sector_index()["pharmacy"]["name_ar"]
            # AIFieldRouter: كل ما ليس مجموعة تشغيلية → بروفايل (الصيدلية بلا مجموعات تشغيلية)
            pharmacy_fields = load_sector_kg("pharmacy")["fields"]
            assert ctx.operational_fields == {}
            assert len(ctx.profile_fields) == len(pharmacy_fields) == 28

        # 2) الترميم الأول: يملأ الأعمدة والسجل
        assert backfill_dna_columns() == 1
        tenant = db.session.get(Tenant, tenant.id)
        assert tenant.sector == "pharmacy"
        assert tenant.sub_sector == "community_pharmacy"
        dna = tenant.dna_json
        assert dna["sector"] == "pharmacy"
        assert dna["active_modules"] == ["inventory", "items", "pos"]
        assert dna["terminology"]["nav.items"] == "الأدوية والمستحضرات"
        assert dna["capabilities"] == ["inventory"]
        first_generated_at = dna["generated_at"]

        # 3) idempotent: التشغيل الثاني لا يغيّر شيئاً ولا يُعيد توليد السجل
        assert backfill_dna_columns() == 0
        tenant = db.session.get(Tenant, tenant.id)
        assert tenant.dna_json["generated_at"] == first_generated_at

        # 4) بعد الترميم المصدر هو السجل المطبّع
        with app.test_request_context():
            session["current_tenant_id"] = tenant.id
            ctx = get_sector_context()
            assert ctx.source == SOURCE_DNA_JSON
            assert ctx.code == "pharmacy"

    def test_column_only_tenant_is_resolved_from_column_and_backfilled(self, app, db):
        from modules.tenants.models.tenant_model import Tenant

        tenant = make_tenant(db, "شركة عمود فقط")
        tenant.sector = "logistics"                  # الحالة الوحيدة التي كتبت العمود يدوياً
        db.session.commit()

        ctx = get_sector_context(tenant)
        assert ctx.source == SOURCE_COLUMN and ctx.code == "logistics"
        # المجموعات التشغيلية (sender/receiver/package/transport/customs/warehouse/payment/timeline/workflow)
        from core.profiles.ui_profile import AIFieldRouter

        logistics = load_sector_kg("logistics")
        ops_groups = set(AIFieldRouter.OPERATIONS_GROUPS)
        n_ops = sum(1 for f in logistics["fields"] if f.get("group") in ops_groups)
        assert "sender_name" in ctx.operational_fields and len(ctx.operational_fields) == n_ops == 27
        # general + meta فقط → بروفايل
        assert len(ctx.profile_fields) == len(logistics["fields"]) - n_ops == 4

        assert backfill_dna_columns() == 1
        tenant = db.session.get(Tenant, tenant.id)
        assert tenant.dna_json["sector"] == "logistics"
        assert backfill_dna_columns() == 0

    def test_backfill_skips_tenants_without_any_dna(self, app, db):
        from modules.tenants.models.tenant_model import Tenant

        tenant = make_tenant(db, "شركة بلا DNA")
        make_tenant(db, "أخرى بلا DNA")

        assert backfill_dna_columns() == 0
        tenant = db.session.get(Tenant, tenant.id)
        assert tenant.sector is None
        assert tenant.dna_json is None
        ctx = get_sector_context(tenant)
        assert ctx.source == SOURCE_DEFAULT and ctx.is_resolved is False

    def test_backfill_leaves_existing_normalized_record_untouched(self, app, db):
        """شركة سجلّها المطبّع مكتمل (مؤسَّسة بعد الترميم): لا يُعاد توليد سجلها."""
        from modules.tenants.models.tenant_model import Tenant

        stamp = "2027-01-01T00:00:00+00:00"
        tenant = make_tenant(db, "شركة حديثة")
        tenant.sector = "retail"
        tenant.sub_sector = "x"
        tenant.dna_json = {"schema_version": "2.0", "sector": "retail",
                           "sub_sector": "x", "generated_at": stamp}
        db.session.commit()

        assert backfill_dna_columns() == 0
        tenant = db.session.get(Tenant, tenant.id)
        assert tenant.dna_json["generated_at"] == stamp

    def test_backfill_fills_columns_from_a_complete_record_without_regenerating_it(
        self, app, db
    ):
        """السجل المطبّع هو الحقيقة: أعمدة ناقصة تُملأ منه، والسجل لا يُعاد توليده."""
        from modules.tenants.models.tenant_model import Tenant

        stamp = "2027-01-01T00:00:00+00:00"
        tenant = make_tenant(db, "شركة سجل فقط")
        tenant.dna_json = {"schema_version": "2.0", "sector": "pharmacy",
                           "sub_sector": "drugstore", "generated_at": stamp}
        db.session.commit()

        assert backfill_dna_columns() == 1
        tenant = db.session.get(Tenant, tenant.id)
        assert tenant.sector == "pharmacy" and tenant.sub_sector == "drugstore"
        assert tenant.dna_json["generated_at"] == stamp
        assert backfill_dna_columns() == 0


# ============================================================
#   4) الموردون: القراءة موحّدة عبر SectorContext
# ============================================================

class TestSuppliersReadThroughContext:

    def test_supplier_report_labels_come_from_the_tenant_supplier_kg(self, app, db):
        """قبل الترميم: fallback قطاع غير موجود → KG فارغ → تسميات مفاتيح خام."""
        from flask import session
        from modules.suppliers.models.suppliers_model import Supplier
        from modules.suppliers.services.suppliers_service import get_supplier_report_data
        from modules.suppliers.services.suppliers_service import list_suppliers

        kg = load_sector_kg("logistics", "supplier")
        sample = next(f for f in kg["fields"] if f.get("name") and f.get("label_ar"))

        tenant = make_tenant(db, "شركة لوجستيات")
        tenant.settings_json = {"dna": {"sector": "logistics", "business_model": "products"}}
        supplier = Supplier(name="مورد شحن", tenant_id=tenant.id,
                           dynamic_fields={sample["name"]: "قيمة"})
        db.session.add(supplier)
        db.session.commit()

        with app.test_request_context():
            session["current_tenant_id"] = tenant.id

            # القائمة: كانت تقرأ tenant.sector (NULL) — الآن تعمل بلا خطأ وبالقطاع الصحيح
            assert isinstance(list_suppliers(filters={}), list)

            report = get_supplier_report_data(supplier.id)["report"]
            labelled = {g["key"]: g["label"] for g in report["dynamic"]}
            assert labelled[sample["name"]] == sample["label_ar"]   # كان "supplier_name"

    def test_supplier_listing_reads_sector_from_context(self, app, db, monkeypatch):
        """قياس مباشر: محمّل KG يُستدعى بقطاع المستأجر (وليس None)."""
        from flask import session
        from modules.suppliers.services import suppliers_service as svc

        tenant = make_tenant(db, "شركة صيدلية")
        tenant.settings_json = {"dna": {"sector": "pharmacy"}}
        db.session.commit()

        captured = []

        def spy(sector_code, mode="customer"):
            captured.append((sector_code, mode))
            return {}

        monkeypatch.setattr(svc, "load_sector_kg", spy)

        with app.test_request_context():
            session["current_tenant_id"] = tenant.id
            svc.list_suppliers(filters={})

        assert captured == [("pharmacy", "supplier")]


# ============================================================
#   5) التغطية: 35 قطاعاً + غير المعروف
# ============================================================

class TestSectorCoverage:

    def test_every_index_sector_resolves_with_fields_routed_from_its_kg(self):
        from core.dna.sector_profile import get_sector_profile

        for code in sorted(load_sector_index()):
            ctx = get_sector_context(SimpleNamespace(
                id=0, sector=code, sub_sector="", dna_json=None,
                settings_json=None, business_model="",
            ))
            assert ctx.code == code and ctx.is_known and ctx.is_resolved, code
            assert ctx.name_ar and ctx.name_ar != code, code

            kg = get_sector_profile(code)
            names = {f["name"] for f in kg.get("fields", []) if isinstance(f, dict)}
            routed = set(ctx.profile_fields) | set(ctx.operational_fields)
            assert routed <= names, code            # لا حقل مُختلق
            assert set(ctx.profile_fields).isdisjoint(ctx.operational_fields), code
            assert ctx.rules == (kg.get("rules") or {}) and isinstance(ctx.rules, dict)

    def test_unknown_sector_falls_back_to_general_and_default_context(self, app):
        unknown = get_sector_context(SimpleNamespace(
            id=0, sector="no_such_sector", sub_sector="", dna_json=None,
            settings_json=None, business_model="",
        ))
        assert unknown.code == "no_such_sector"      # يُعرض كما خُزّن — لا يُختلق قطاع
        assert unknown.is_known is False and unknown.is_resolved is True
        assert unknown.profile_fields == {} and unknown.operational_fields == {}
        assert unknown.kg == {}

        with app.test_request_context():           # لا مستأجر في الجلسة
            ctx = get_sector_context(None)
            assert ctx.code == DEFAULT_SECTOR
            assert ctx.source == SOURCE_DEFAULT and ctx.is_resolved is False


# ============================================================
#   6) الكاش لكل طلب
# ============================================================

class TestRequestCache:

    def test_context_is_cached_per_request_and_invalidated_when_identity_changes(
        self, app, db
    ):
        from flask import session

        tenant = make_tenant(db, "شركة الكاش")
        tenant.sector = "retail"
        db.session.commit()

        with app.test_request_context():
            session["current_tenant_id"] = tenant.id
            first = get_sector_context()
            assert get_sector_context() is first
            assert get_sector_context(tenant) is first

            tenant.sector = "pharmacy"
            db.session.commit()
            changed = get_sector_context()
            assert changed is not first and changed.code == "pharmacy"

        with app.app_context(), app.test_request_context():   # طلب جديد بسياق جديد = كاش جديد
            session["current_tenant_id"] = tenant.id
            assert get_sector_context() is not changed

    def test_profile_fields_are_copies_so_callers_cannot_pollute_the_cache(self):
        from core.dna.sector_profile import get_sector_profile

        logistics = load_sector_kg("logistics")
        non_ops = sum(1 for f in logistics["fields"] if f.get("group") in ("general", "meta"))

        a = get_sector_context(SimpleNamespace(
            id=0, sector="logistics", sub_sector="", dna_json=None,
            settings_json=None, business_model="",
        ))
        a.profile_fields.clear()
        a.kg["rules"] = {"polluted": True}
        b = get_sector_context(SimpleNamespace(
            id=1, sector="logistics", sub_sector="", dna_json=None,
            settings_json=None, business_model="",
        ))
        assert len(b.profile_fields) == non_ops == 4
        assert "polluted" not in b.rules and b.kg is not a.kg
        # الكاش المشترك نفسه (KG) لم يُلوَّث
        assert "polluted" not in (get_sector_profile("logistics").get("rules") or {})


# ============================================================
#   7) صفحة بيانات المنشأة تعرض الـ DNA الحقيقي
# ============================================================

class TestSettingsPageShowsDna:

    def test_company_settings_page_renders_the_real_sector(self, app, db, client):
        _make_system_owner(db)
        _sync_permissions()
        _login(client, SYSTEM_OWNER_EMAIL, SYSTEM_OWNER_PASSWORD)
        _found_company(client, "dna-owner-5@test.local")

        client.get("/auth/logout")
        assert _login(client, "dna-owner-5@test.local", BUILDER_PASSWORD).status_code == 302

        r = client.get("/settings/company")
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert 'value="المطاعم"' in html               # كان "غير محدد"
        assert "وجبات سريعة" in html                   # تسميات الأنشطة الفرعية
        assert "نقطة بيع — فوترة فورية" in html       # مُشتق من الوحدات المفعّلة


# ============================================================
#   8) بيانات الاعتماد لا تُخزَّن أبداً في settings_json["dna"]
#      (معالج التأسيس كان يخزّن كلمة مرور المالك نصاً خاماً)
# ============================================================

def _raw_settings_rows():
    """قراءة عمود settings_json كما هو مخزَّن فعلاً في قاعدة البيانات (نص JSON خام)."""
    from sqlalchemy import text

    rows = db.session.execute(text("SELECT id, settings_json FROM tenants")).fetchall()
    return {r[0]: str(r[1]) for r in rows}


class TestCredentialsNeverPersisted:

    def test_credential_key_matcher(self):
        from core.dna.context import is_credential_key, scrub_credentials

        for key in ("owner_password", "password", "passwd", "api_token", "access_token",
                    "refresh_token", "secret", "client_secret", "api_key", "credentials"):
            assert is_credential_key(key), key
        for key in ("owner_email", "owner_name", "currency", "token_count", "sector", "capabilities"):
            assert not is_credential_key(key), key

        assert scrub_credentials({"a": 1, "owner_password": "x", "nested": {"api_token": "t", "keep": 2},
                                   "list": [{"password": "p"}, "ok"]}) == \
            {"a": 1, "nested": {"keep": 2}, "list": [{}, "ok"]}

    def test_finalize_never_persists_owner_password(self, app, db, client):
        from modules.tenants.models.tenant_model import Tenant

        _make_system_owner(db)
        _sync_permissions()
        _login(client, SYSTEM_OWNER_EMAIL, SYSTEM_OWNER_PASSWORD)
        tenant = _found_company(client, "secure-owner@test.local")
        db.session.commit()

        raw = _raw_settings_rows()[tenant.id]
        assert "owner_password" not in raw
        assert BUILDER_PASSWORD not in raw          # نص خام في قاعدة البيانات؟ لا

        tenant = db.session.get(Tenant, tenant.id)
        assert tenant.settings_json["dna"]["sector"] == "restaurant"   # بقية الحالة سليمة
        assert tenant.settings_json["active_modules"]                 # بقية الإعدادات سليمة

        # كلمة المرور استُخدمت لإنشاء الحساب فقط — الدخول بها يعمل
        client.get("/auth/logout")
        assert _login(client, "secure-owner@test.local", BUILDER_PASSWORD).status_code == 302

    def test_boot_scrub_cleans_legacy_rows_and_is_idempotent(self, app, db):
        from modules.tenants.models.tenant_model import Tenant
        from core.dna.context import scrub_dna_state_credentials

        legacy_plain = make_tenant(db, "قديمة بكلمة")
        legacy_plain.settings_json = {"dna": {"sector": "retail", "owner_password": "Legacy#12345",
                                              "owner_email": "a@b.c"}}
        legacy_nested = make_tenant(db, "قديمة بمتداخل")
        legacy_nested.settings_json = {"dna": {"sector": "pharmacy",
                                               "nested": {"api_token": "tok_abc", "name": "x"},
                                               "refresh_token": "r1"},
                                       "active_modules": ["pos"]}
        clean = make_tenant(db, "نظيفة")
        clean.settings_json = {"dna": {"sector": "retail", "owner_name": "مالك"}}
        no_dna = make_tenant(db, "بلا حالة")
        db.session.commit()

        assert scrub_dna_state_credentials() == 2

        # قاعدة البيانات كلها خالية من أي بيانات اعتماد داخل حالة الـ DNA
        for tid, blob in _raw_settings_rows().items():
            assert "owner_password" not in blob and "Legacy#12345" not in blob
            assert "api_token" not in blob and "tok_abc" not in blob
            assert "refresh_token" not in blob
            assert '"r1"' not in blob

        legacy_plain = db.session.get(Tenant, legacy_plain.id)
        legacy_nested = db.session.get(Tenant, legacy_nested.id)
        assert legacy_plain.settings_json["dna"] == {"sector": "retail", "owner_email": "a@b.c"}
        assert legacy_nested.settings_json["dna"] == {"sector": "pharmacy", "nested": {"name": "x"}}
        assert legacy_nested.settings_json["active_modules"] == ["pos"]
        assert db.session.get(Tenant, clean.id).settings_json["dna"] == {"sector": "retail", "owner_name": "مالك"}
        # شركة settings_json خاوٍ (NULL) لا يُلمَس
        assert db.session.get(Tenant, no_dna.id).settings_json is None

        # idempotent: التشغيل الثاني لا يغيّر شيئاً
        assert scrub_dna_state_credentials() == 0
        assert legacy_plain.settings_json["dna"] == {"sector": "retail", "owner_email": "a@b.c"}
