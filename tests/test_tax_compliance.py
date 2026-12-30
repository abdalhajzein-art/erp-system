# -*- coding: utf-8 -*-
"""
اختبارات طبقة الامتثال الضريبي المتقدمة:
  ZATCA TLV + QR قابل للمسح، محرك VAT حسب الفترة، سلسلة السلامة المالية،
  قفل الفترات على كل نقاط الترحيل، صلاحيات RBAC على الامتثال، سجل التدقيق، تصدير CSV.
"""
import base64
import io
from datetime import date, datetime, timedelta

import pytest

from tests.conftest import make_tenant, make_item, make_user
from extensions import db
from modules.tax_compliance.models.compliance_model import (
    ComplianceAuditLog,
    FiscalPeriodLock,
    TaxSetting,
    is_date_locked,
)
from modules.tax_compliance.services import vat_engine
from modules.tax_compliance.services import zatca_service
from modules.tax_compliance.services.fiscal_chain import (
    GENESIS,
    canonical_doc,
    compute_doc_hash,
    seal_sale,
    verify_chain,
    verify_sale,
)


# ============================================================
#   مساعدات
# ============================================================

def login_client(client, user, tenant):
    """يسجل دخولاً حقيقياً عبر /auth/login — نفس مسار المستخدم الفعلي."""
    r = client.post("/auth/login", data={"identifier": user.email, "password": "Test#12345"})
    assert r.status_code == 302, f"login failed: {r.status_code}"
    return client


def make_supplier(db, tenant_id):
    from modules.suppliers.models.suppliers_model import Supplier
    sup = Supplier(tenant_id=tenant_id, name=f"مورد {tenant_id}")
    db.session.add(sup)
    db.session.commit()
    return sup


def make_po(db, tenant_id, when, total, captured_tax=0.0, status="approved"):
    from modules.purchase_orders.models.purchase_order_model import PurchaseOrder
    from tests.conftest import make_warehouse
    sup = make_supplier(db, tenant_id)
    wh = make_warehouse(db, tenant_id)
    po = PurchaseOrder(
        tenant_id=tenant_id, supplier_id=sup.id, warehouse_id=wh.id,
        po_number=f"PO-{sup.id}-{abs(hash((tenant_id, total, when))) % 1000000}",
        status=status, order_date=when, total_amount=total, grand_total=total + captured_tax,
        tax_amount=captured_tax,
    )
    db.session.add(po)
    db.session.commit()
    return po


def make_pos_sale(db, tenant_id, total, created_at=None, receipt_no=None, items=None):
    from modules.pos.models.pos_model import PosSale

    sale = PosSale(
        tenant_id=tenant_id,
        receipt_no=receipt_no or f"POS-{tenant_id}-{abs(hash((tenant_id, total, created_at))) % 1000000:06d}",
        payment_method="cash",
        subtotal=total,
        discount=0.0,
        total=float(total),
        paid=float(total),
        change_due=0.0,
        items_json=items or [{"id": 1, "code": "X", "name": "صنف", "qty": 1.0, "price": float(total), "total": float(total)}],
        created_at=created_at or datetime.utcnow(),
    )
    db.session.add(sale)
    db.session.commit()
    return sale


def sealed_series(db, tenant_id, totals, start=None):
    """ينشئ سلسلة فواتير مختومة متتابعة (نفس ما يفعله POS checkout)."""
    from modules.tax_compliance.services.fiscal_chain import last_sealed_hash

    start = start or datetime.utcnow()
    out = []
    for i, t in enumerate(totals):
        s = make_pos_sale(db, tenant_id, t, created_at=start + timedelta(minutes=i))
        seal_sale(s, last_sealed_hash(tenant_id) if i == 0 else out[-1].doc_hash)
        db.session.commit()
        out.append(s)
    return out


def csrf_from(html):
    import re
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    return m.group(1) if m else None


# ============================================================
#   1) ZATCA TLV — المواصفة والاستقرار
# ============================================================

class TestZatcaTlv:

    def test_phase1_tags_round_trip(self):
        b64 = zatca_service.build_phase1_tlv("شركة الاختبار", "310123456700003", "2026-12-30T10:00:00Z", 115.0, 15.0)
        parsed = zatca_service.parse_tlv(b64)
        assert parsed[1] == "شركة الاختبار"
        assert parsed[2] == "310123456700003"
        assert parsed[3] == "2026-12-30T10:00:00Z"
        assert parsed[4] == "115.00"
        assert parsed[5] == "15.00"

    def test_arabic_seller_name_byte_length(self):
        # طول البايتات وليس المحارف — الخطأ الشائع بمواصفة TLV
        b64 = zatca_service.build_phase1_tlv("محل أبو بكر للتجارة", "300000000000003", "2026-01-01T00:00:00Z", 10, 1)
        raw = base64.b64decode(b64)
        name_len = raw[1]
        name_bytes = "محل أبو بكر للتجارة".encode("utf-8")
        assert name_len == len(name_bytes)
        assert raw[2:2 + name_len] == name_bytes

    def test_oversized_value_rejected(self):
        with pytest.raises(ValueError):
            zatca_service.build_phase1_tlv("x" * 300, "1", "t", 1, 0)

    def test_legacy_wrapper_matches_service(self):
        from modules.tax_compliance.models.compliance_model import build_zatca_tlv_qr
        a = build_zatca_tlv_qr("A", "B", "2026-01-01T00:00:00Z", 100, 15)
        b = zatca_service.build_phase1_tlv("A", "B", "2026-01-01T00:00:00Z", 100, 15)
        assert a == b


# ============================================================
#   2) QR حقيقي قابل للمسح — يُفك ترميزه فعلياً بـ OpenCV
# ============================================================

class TestQrScannable:

    def test_svg_has_matrix_and_white_bg(self):
        b64 = zatca_service.build_phase1_tlv("S", "V", "2026-01-01T00:00:00Z", 10, 1.5)
        svg = zatca_service.tlv_to_svg(b64)
        assert svg.startswith("<svg") and 'shape-rendering="crispEdges"' in svg
        assert "<path" in svg and 'fill="#000"' in svg

    def test_qr_decodes_to_exact_tlv(self):
        """الحاسم: يرسم المصفوفة PNG ويفك ترميزه — يجب أن يعيد نفس الـ base64."""
        cv2 = pytest.importorskip("cv2", reason="OpenCV غير مثبت — تحقق المسح يتخطى")
        PIL_Image = pytest.importorskip("PIL.Image", reason="Pillow غير مثبت")
        import numpy as np

        b64 = zatca_service.build_phase1_tlv("شركة الاختبار للتجارة", "310123456700003", "2026-12-30T10:00:00Z", 1150.0, 150.0)
        matrix = zatca_service.qr_matrix(b64)
        scale = 12
        n = len(matrix)
        img = PIL_Image.new("L", (n * scale, n * scale), 255)
        px = img.load()
        for y, row in enumerate(matrix):
            for x, dark in enumerate(row):
                if dark:
                    for dy in range(scale):
                        for dx in range(scale):
                            px[x * scale + dx, y * scale + dy] = 0
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        arr = np.frombuffer(buf.getvalue(), dtype=np.uint8)
        decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imdecode(arr, cv2.IMREAD_COLOR))
        assert decoded == b64

    def test_missing_qrcode_lib_falls_back_to_none_not_crash(self, monkeypatch):
        """بدون مكتبة qrcode (خادم لم يثبتها) يجب ألا ينكسر الإيصال."""
        import builtins
        real_import = builtins.__import__

        def _blocked(name, *a, **k):
            if name == "qrcode":
                raise ImportError("simulated missing qrcode")
            return real_import(name, *a, **k)

        monkeypatch.setattr(builtins, "__import__", _blocked)
        assert zatca_service.tlv_to_svg("abc") is None

    def test_receipt_page_survives_missing_lib(self, app, db, client):
        """الإيصال يعرض الحمولة نصاً كحل بديل بدل 500."""
        from modules.tax_compliance.services import zatca_service as zs
        tenant = make_tenant(db)
        item = make_item(db, tenant.id, "صنف")
        user = make_user(db, tenant.id, "cashier2")
        db.session.add(TaxSetting(tenant_id=tenant.id, vat_rate=15.0, vat_enabled=True, zatca_qr_enabled=True))
        db.session.commit()
        login_client(client, user, tenant)
        monkey = pytest.MonkeyPatch()
        monkey.setattr(zs, "tlv_to_svg", lambda b64, box_size=4: None)
        try:
            r = client.post("/pos/checkout", json={"items": [{"id": item.id, "qty": 1, "price": 100.0}], "paid": 100.0})
            assert r.status_code == 200
            html = client.get(f"/pos/receipt/{r.get_json()['sale_id']}").get_data(as_text=True)
            assert "ZATCA TLV:" in html and "<svg" not in html
        finally:
            monkey.undo()


# ============================================================
#   3) محرك VAT — الحساب والفترات
# ============================================================

class TestVatEngine:

    def test_inclusive_split(self):
        assert vat_engine.vat_from_inclusive(115.0, 15.0) == (100.0, 15.0)
        assert vat_engine.vat_from_inclusive(114.0, 14.0) == (100.0, 14.0)
        assert vat_engine.vat_from_inclusive(100.0, 0) == (100.0, 0.0)

    def test_period_ranges(self):
        s, e = vat_engine.month_range(date(2026, 12, 15))
        assert (s, e) == (date(2026, 12, 1), date(2026, 12, 31))
        s, e = vat_engine.quarter_range(date(2026, 11, 15))
        assert (s, e) == (date(2026, 10, 1), date(2026, 12, 31))
        s, e = vat_engine.year_range(date(2026, 3, 1))
        assert (s, e) == (date(2026, 1, 1), date(2026, 12, 31))

    def test_return_filters_by_period_and_nets_input(self, db):
        tenant = make_tenant(db)
        in_window = datetime(2026, 11, 10, 12, 0, 0)
        make_pos_sale(db, tenant.id, 115.0, created_at=in_window)          # داخل نوفمبر
        make_pos_sale(db, tenant.id, 230.0, created_at=in_window)          # داخل نوفمبر
        make_pos_sale(db, tenant.id, 999.0, created_at=datetime(2026, 12, 5))  # خارج الفترة
        make_pos_sale(db, tenant.id, 50.0, created_at=datetime(2026, 10, 20))  # خارج الفترة

        make_po(db, tenant.id, in_window, 230.0)

        report = vat_engine.compute_vat_return(tenant.id, date(2026, 11, 1), date(2026, 11, 30), True, 15.0)
        assert len(report.output_lines) == 2
        assert report.sales_gross == 345.0
        assert report.output_vat == 45.0            # 345 / 1.15 = 300 → vat 45
        assert len(report.input_lines) == 1
        assert report.input_vat == 30.0             # 230 / 1.15 = 200 → vat 30
        assert report.net_vat == 15.0               # الصافي المستحق

    def test_return_uses_po_captured_tax_when_present(self, db):
        tenant = make_tenant(db)
        make_po(db, tenant.id, datetime(2026, 11, 3), 1000.0, captured_tax=150.0, status="received")
        report = vat_engine.compute_vat_return(tenant.id, date(2026, 11, 1), date(2026, 11, 30), True, 15.0)
        assert report.input_vat == 150.0
        assert report.input_lines[0].taxable_base == 1000.0

    def test_vat_disabled_yields_zero(self, db):
        tenant = make_tenant(db)
        make_pos_sale(db, tenant.id, 115.0, created_at=datetime(2026, 11, 2))
        report = vat_engine.compute_vat_return(tenant.id, date(2026, 11, 1), date(2026, 11, 30), False, 15.0)
        assert report.output_vat == 0.0 and report.vat_rate == 0.0

    def test_csv_export_has_totals(self, db):
        tenant = make_tenant(db)
        make_pos_sale(db, tenant.id, 115.0, created_at=datetime(2026, 11, 2))
        report = vat_engine.compute_vat_return(tenant.id, date(2026, 11, 1), date(2026, 11, 30), True, 15.0)
        csv_text = vat_engine.vat_return_csv(report)
        assert csv_text.startswith("\ufeff")
        assert "الصافي المستحق" in csv_text and "15.00" in csv_text


# ============================================================
#   4) سلسلة السلامة المالية
# ============================================================

class TestFiscalChain:

    def test_sealed_series_verifies(self, db):
        tenant = make_tenant(db)
        sealed_series(db, tenant.id, [100.0, 200.0, 300.0])
        report = verify_chain(tenant.id)
        assert report.ok and report.checked == 3 and report.unsealed == 0

    def test_tampered_total_detected(self, db):
        tenant = make_tenant(db)
        s1, s2, s3 = sealed_series(db, tenant.id, [100.0, 200.0, 300.0])
        s2.total = 2.0  # عبث بعد الإصدار
        db.session.commit()
        report = verify_chain(tenant.id)
        assert not report.ok
        assert [(b["id"], b["reason"]) for b in report.broken] == [(s2.id, "tampered")]

    def test_deleted_middle_sale_detected(self, db):
        tenant = make_tenant(db)
        s1, s2, s3 = sealed_series(db, tenant.id, [100.0, 200.0, 300.0])
        db.session.delete(s2)
        db.session.commit()
        report = verify_chain(tenant.id)
        assert not report.ok
        assert report.broken[0]["reason"] == "chain_break" and report.broken[0]["id"] == s3.id

    def test_legacy_unsealed_sales_reported_not_broken(self, db):
        tenant = make_tenant(db)
        make_pos_sale(db, tenant.id, 50.0, created_at=datetime(2026, 1, 1))  # قديمة بلا ختم
        sealed_series(db, tenant.id, [100.0], start=datetime(2026, 2, 1))
        report = verify_chain(tenant.id)
        assert report.ok and report.unsealed == 1 and report.checked == 1


# ============================================================
#   5) POS checkout — الختم التلقائي والقفل
# ============================================================

class TestPosCheckout:

    def _world(self, db):
        tenant = make_tenant(db)
        item = make_item(db, tenant.id, "صنف نقاط")
        item.base_price = 100.0
        db.session.commit()
        user = make_user(db, tenant.id, "cashier")
        return tenant, item, user

    def test_checkout_seals_sale_and_receipt_has_qr(self, app, db, client):
        tenant, item, user = self._world(db)
        db.session.add(TaxSetting(tenant_id=tenant.id, vat_rate=15.0, vat_enabled=True,
                                  seller_name="محل الاختبار", tax_number="300000000000003", zatca_qr_enabled=True))
        db.session.commit()
        login_client(client, user, tenant)

        r = client.post("/pos/checkout", json={"items": [{"id": item.id, "qty": 2, "price": 100.0}],
                                               "payment_method": "cash", "paid": 200.0})
        assert r.status_code == 200 and r.get_json()["ok"] is True

        from modules.pos.models.pos_model import PosSale
        sale = PosSale.query.filter_by(tenant_id=tenant.id).first()
        assert sale.doc_hash and sale.invoice_uuid and sale.prev_hash == GENESIS
        assert verify_sale(sale) is True

        html = client.get(f"/pos/receipt/{sale.id}").get_data(as_text=True)
        assert "<svg" in html and "ZATCA QR" in html
        assert sale.invoice_uuid in html
        assert "ختم رقمي سليم" in html

    def test_second_sale_links_to_first(self, app, db, client):
        tenant, item, user = self._world(db)
        login_client(client, user, tenant)
        for _ in range(2):
            r = client.post("/pos/checkout", json={"items": [{"id": item.id, "qty": 1, "price": 100.0}], "paid": 100.0})
            assert r.status_code == 200
        from modules.pos.models.pos_model import PosSale
        a, b = PosSale.query.filter_by(tenant_id=tenant.id).order_by(PosSale.id.asc()).all()
        assert b.prev_hash == a.doc_hash
        assert verify_chain(tenant.id).ok

    def test_locked_period_blocks_checkout_with_409(self, app, db, client):
        tenant, item, user = self._world(db)
        login_client(client, user, tenant)
        today = date.today()
        db.session.add(FiscalPeriodLock(tenant_id=tenant.id, name="مقفلة", start_date=today,
                                        end_date=today + timedelta(days=1), is_locked=True))
        db.session.commit()

        r = client.post("/pos/checkout", json={"items": [{"id": item.id, "qty": 1, "price": 100.0}], "paid": 100.0})
        assert r.status_code == 409
        assert "مقفلة" in r.get_json()["error"]
        from modules.pos.models.pos_model import PosSale
        assert PosSale.query.count() == 0


# ============================================================
#   6) قفل الفترات على القيود — طبقة الخدمة
# ============================================================

class TestJournalLock:

    def _entry(self, db, tenant, when, status="draft", auto_post=False):
        from modules.accounting.models.accounting_models import Account, JournalEntry, JournalEntryLine

        cash = Account(tenant_id=tenant.id, code="1000", name="صندوق", account_type="asset")
        rev = Account(tenant_id=tenant.id, code="4000", name="إيرادات", account_type="revenue")
        db.session.add_all([cash, rev])
        db.session.flush()
        e = JournalEntry(tenant_id=tenant.id, entry_no=f"JE-{abs(hash((tenant.id, when))) % 100000}",
                         entry_date=when, status=status, source="manual")
        db.session.add(e)
        db.session.flush()
        db.session.add_all([
            JournalEntryLine(entry_id=e.id, account_id=cash.id, debit=100.0, credit=0.0),
            JournalEntryLine(entry_id=e.id, account_id=rev.id, debit=0.0, credit=100.0),
        ])
        db.session.commit()
        return e.id

    def test_post_rejected_in_locked_period(self, db):
        from modules.accounting.services.accounting_service import post_journal_entry
        tenant = make_tenant(db)
        locked_day = date(2026, 1, 15)
        db.session.add(FiscalPeriodLock(tenant_id=tenant.id, name="يناير", start_date=date(2026, 1, 1),
                                        end_date=date(2026, 1, 31), is_locked=True))
        db.session.commit()
        entry_id = self._entry(db, tenant, datetime(2026, 1, 10))
        with pytest.raises(ValueError, match="مقفلة"):
            post_journal_entry(entry_id)

    def test_post_allowed_in_open_period(self, db):
        from modules.accounting.services.accounting_service import post_journal_entry
        tenant = make_tenant(db)
        entry_id = self._entry(db, tenant, datetime(2026, 3, 10))
        assert post_journal_entry(entry_id) is True

    def test_cancel_posted_in_locked_period_rejected(self, db):
        from modules.accounting.services.accounting_service import cancel_journal_entry
        tenant = make_tenant(db)
        db.session.add(FiscalPeriodLock(tenant_id=tenant.id, name="يناير", start_date=date(2026, 1, 1),
                                        end_date=date(2026, 1, 31), is_locked=True))
        db.session.commit()
        entry_id = self._entry(db, tenant, datetime(2026, 1, 10), status="posted")
        with pytest.raises(ValueError, match="مقفلة"):
            cancel_journal_entry(entry_id)

    def test_auto_post_create_rejected_in_locked_period(self, db):
        from modules.accounting.services.accounting_service import create_journal_entry
        from modules.accounting.models.accounting_models import Account
        tenant = make_tenant(db)
        db.session.add(FiscalPeriodLock(tenant_id=tenant.id, name="يناير", start_date=date(2026, 1, 1),
                                        end_date=date(2026, 1, 31), is_locked=True))
        cash = Account(tenant_id=tenant.id, code="1000", name="صندوق", account_type="asset")
        rev = Account(tenant_id=tenant.id, code="4000", name="إيرادات", account_type="revenue")
        db.session.add_all([cash, rev])
        db.session.commit()
        with pytest.raises(ValueError, match="مقفلة"):
            create_journal_entry(
                {"tenant_id": tenant.id, "entry_date": "2026-01-10"},
                [{"account_id": cash.id, "debit": 100, "credit": 0},
                 {"account_id": rev.id, "debit": 0, "credit": 100}],
                auto_post=True,
            )
        # كمسودة يُسمح — الترحيل هو نقطة القفل
        eid = create_journal_entry(
            {"tenant_id": tenant.id, "entry_date": "2026-01-10"},
            [{"account_id": cash.id, "debit": 100, "credit": 0},
             {"account_id": rev.id, "debit": 0, "credit": 100}],
            auto_post=False,
        )
        assert eid


# ============================================================
#   7) RBAC على الامتثال + سجل التدقيق + CSV
# ============================================================

class TestComplianceRbacAndAudit:

    def test_viewer_without_permission_gets_403(self, app, db, client):
        tenant = make_tenant(db)
        user = make_user(db, tenant.id, "noperm", role_name="Viewer", permissions=("customers.view",))
        login_client(client, user, tenant)
        assert client.get("/compliance/").status_code == 403
        assert client.post("/compliance/settings", data={"vat_rate": "15"}).status_code == 403
        assert client.post("/compliance/locks/create", data={"name": "x", "start_date": "2026-01-01", "end_date": "2026-01-31"}).status_code == 403

    def test_view_only_can_read_but_not_manage(self, app, db, client):
        tenant = make_tenant(db)
        user = make_user(db, tenant.id, "viewer", role_name="Auditor", permissions=("compliance.view",))
        login_client(client, user, tenant)
        assert client.get("/compliance/").status_code == 200
        assert client.get("/compliance/chain/verify").status_code == 200
        assert client.post("/compliance/settings", data={"vat_rate": "15"}).status_code == 403

    def test_manage_saves_setting_and_writes_audit(self, app, db, client):
        tenant = make_tenant(db)
        user = make_user(db, tenant.id, "owner", role_name="Owner", permissions=("compliance.view", "compliance.manage"))
        login_client(client, user, tenant)
        html = client.get("/compliance/").get_data(as_text=True)
        token = csrf_from(html)
        assert token

        r = client.post("/compliance/settings", data={
            "csrf_token": token, "country_code": "SA", "vat_enabled": "on", "vat_rate": "15",
            "tax_number": "300000000000003", "seller_name": "شركة الاختبار", "zatca_qr_enabled": "on",
        })
        assert r.status_code == 302
        setting = TaxSetting.query.filter_by(tenant_id=tenant.id).first()
        assert setting and setting.vat_rate == 15.0 and setting.tax_number == "300000000000003"

        log = ComplianceAuditLog.query.filter_by(tenant_id=tenant.id).first()
        assert log and log.action == "tax_settings.update" and log.user_id == user.id
        assert log.after_json["tax_number"] == "300000000000003"
        assert log.before_json is None  # أول إنشاء

        # تعديل ثانٍ يسجل قبل/بعد
        r = client.post("/compliance/settings", data={
            "csrf_token": token, "country_code": "EG", "vat_enabled": "on", "vat_rate": "14",
            "tax_number": "", "seller_name": "", "zatca_qr_enabled": "on",
        })
        logs = ComplianceAuditLog.query.filter_by(tenant_id=tenant.id).order_by(ComplianceAuditLog.id.desc()).all()
        assert len(logs) == 2
        assert logs[0].before_json["vat_rate"] == 15.0 and logs[0].after_json["vat_rate"] == 14.0

    def test_lock_toggle_audited(self, app, db, client):
        tenant = make_tenant(db)
        user = make_user(db, tenant.id, "owner", role_name="Owner", permissions=("compliance.view", "compliance.manage"))
        login_client(client, user, tenant)
        html = client.get("/compliance/").get_data(as_text=True)
        token = csrf_from(html)
        r = client.post("/compliance/locks/create", data={
            "csrf_token": token, "name": "الربع الأول", "start_date": "2026-01-01", "end_date": "2026-03-31",
        })
        assert r.status_code == 302
        lock = FiscalPeriodLock.query.filter_by(tenant_id=tenant.id).first()
        assert lock and lock.is_locked

        r = client.post(f"/compliance/locks/{lock.id}/toggle", data={"csrf_token": token})
        assert r.status_code == 302
        assert db.session.get(FiscalPeriodLock, lock.id).is_locked is False
        actions = [l.action for l in ComplianceAuditLog.query.filter_by(tenant_id=tenant.id).order_by(ComplianceAuditLog.id.asc()).all()]
        assert actions == ["fiscal_lock.create", "fiscal_lock.toggle"]

    def test_compliance_page_shows_vat_and_chain(self, app, db, client):
        tenant = make_tenant(db)
        user = make_user(db, tenant.id, "owner", role_name="Owner", permissions=("compliance.view", "compliance.manage"))
        sealed_series(db, tenant.id, [115.0], start=datetime.now().replace(day=1, hour=12, minute=0, second=0))
        login_client(client, user, tenant)
        html = client.get("/compliance/?period=year").get_data(as_text=True)
        assert "ضريبة المخرجات" in html and "15.00" in html
        assert "سليمة" in html

    def test_csv_export_endpoint(self, app, db, client):
        tenant = make_tenant(db)
        user = make_user(db, tenant.id, "owner", role_name="Owner", permissions=("compliance.view",))
        make_pos_sale(db, tenant.id, 115.0, created_at=datetime.now().replace(day=1, hour=12, minute=0, second=0))
        login_client(client, user, tenant)
        first = date.today().replace(day=1).isoformat()
        last = (date.today().replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        r = client.get(f"/compliance/vat/export.csv?from={first}&to={last}")
        assert r.status_code == 200
        assert "text/csv" in r.headers["Content-Type"]
        body = r.get_data(as_text=True)
        assert body.startswith("\ufeff") and "الصافي المستحق" in body


# ============================================================
#   8) إسناد الصلاحيات للأدوار القائمة
# ============================================================

class TestPermissionBackfill:

    def test_role_with_accounting_post_inherits_compliance(self, db):
        from rbac.utils.permission_map import sync_permissions_to_db, backfill_inherited_permissions
        sync_permissions_to_db()
        tenant = make_tenant(db)
        make_user(db, tenant.id, "bookkeeper", role_name="Bookkeeper", permissions=("accounting.post", "accounting.view"))

        granted = backfill_inherited_permissions()
        assert granted >= 2  # compliance.manage + compliance.view

        from rbac.models.permissions import Permission
        from rbac.models.rolepermissions import RolePermission
        from rbac.models.roles import Role
        role = Role.query.filter_by(tenant_id=tenant.id, name="Bookkeeper").first()
        codes = {rp.permission.code for rp in RolePermission.query.filter_by(role_id=role.id).all()}
        assert {"compliance.manage", "compliance.view"} <= codes

        assert backfill_inherited_permissions() == 0  # idempotent

    def test_role_without_accounting_gets_nothing(self, db):
        from rbac.utils.permission_map import sync_permissions_to_db, backfill_inherited_permissions
        sync_permissions_to_db()
        tenant = make_tenant(db)
        make_user(db, tenant.id, "sales", role_name="SalesOnly", permissions=("customers.view",))
        backfill_inherited_permissions()
        from rbac.models.rolepermissions import RolePermission
        from rbac.models.roles import Role
        role = Role.query.filter_by(tenant_id=tenant.id, name="SalesOnly").first()
        codes = {rp.permission.code for rp in RolePermission.query.filter_by(role_id=role.id).all()}
        assert "compliance.manage" not in codes and "compliance.view" not in codes
