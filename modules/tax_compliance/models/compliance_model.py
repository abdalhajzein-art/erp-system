from datetime import datetime
from extensions import db

COUNTRY_VAT_PRESETS = {
    "SA": {"name": "المملكة العربية السعودية (ZATCA)", "rate": 15.0},
    "EG": {"name": "جمهورية مصر العربية (ETA)", "rate": 14.0},
    "AE": {"name": "الإمارات العربية المتحدة", "rate": 5.0},
    "JO": {"name": "الأردن", "rate": 16.0},
    "BH": {"name": "البحرين", "rate": 10.0},
    "OM": {"name": "سلطنة عُمان", "rate": 5.0},
    "SY": {"name": "سوريا", "rate": 0.0},
    "OTHER": {"name": "دولة أخرى / مخصص", "rate": 0.0},
}


class TaxSetting(db.Model):
    """إعدادات الضريبة والفوترة الإلكترونية لكل شركة"""
    __tablename__ = "tax_settings"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, unique=True, index=True)

    country_code = db.Column(db.String(10), default="SA")
    vat_enabled = db.Column(db.Boolean, default=True)
    vat_rate = db.Column(db.Float, default=15.0)  # %
    tax_number = db.Column(db.String(80), nullable=True)
    seller_name = db.Column(db.String(200), nullable=True)
    zatca_qr_enabled = db.Column(db.Boolean, default=True)

    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class FiscalPeriodLock(db.Model):
    """قفل الفترات المحاسبية / السنة المالية لمنع التعديل بعد الإقفال"""
    __tablename__ = "fiscal_period_locks"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    name = db.Column(db.String(120), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    is_locked = db.Column(db.Boolean, default=True, index=True)

    locked_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    locked_at = db.Column(db.DateTime, default=datetime.utcnow)


def build_zatca_tlv_qr(seller_name: str, tax_number: str, timestamp_iso: str, total: float, vat_amount: float) -> str:
    """
    توليد رمز QR متوافق مع هيئة الزكاة والضريبة والجمارك (ZATCA Phase 1 - TLV Base64)
    بدون أي اعتماديات خارجية.
    """
    import base64

    def _tlv(tag: int, value: str) -> bytes:
        val_bytes = (value or "").encode("utf-8")
        return bytes([tag, len(val_bytes)]) + val_bytes

    payload = (
        _tlv(1, seller_name or "DNA ERP")
        + _tlv(2, tax_number or "000000000000000")
        + _tlv(3, timestamp_iso)
        + _tlv(4, f"{float(total or 0):.2f}")
        + _tlv(5, f"{float(vat_amount or 0):.2f}")
    )
    return base64.b64encode(payload).decode("ascii")


def is_date_locked(tenant_id: int, target_date) -> bool:
    """يتحقق هل التاريخ يقع داخل فترة محاسبية مقفلة لهذا المستأجر."""
    if not tenant_id or not target_date:
        return False
    d = target_date.date() if isinstance(target_date, datetime) else target_date
    lock = FiscalPeriodLock.query.filter(
        FiscalPeriodLock.tenant_id == tenant_id,
        FiscalPeriodLock.is_locked.is_(True),
        FiscalPeriodLock.start_date <= d,
        FiscalPeriodLock.end_date >= d,
    ).first()
    return lock is not None
