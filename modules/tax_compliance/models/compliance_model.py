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
    توليد حمولة QR متوافقة مع هيئة الزكاة والضريبة والجمارك (ZATCA Phase 1 - TLV Base64).
    يُستخدم للرسم كرمز QR حقيقي عبر services.zatca_service.tlv_to_svg.
    """
    from modules.tax_compliance.services.zatca_service import build_phase1_tlv

    return build_phase1_tlv(seller_name, tax_number, timestamp_iso, total, vat_amount)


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


class ComplianceAuditLog(db.Model):
    """سجل تدقيق لكل تغيير يطال الإعدادات الضريبية أو قفل الفترات — متطلب أساسي للمدققين."""
    __tablename__ = "compliance_audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=False, index=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    action = db.Column(db.String(60), nullable=False)      # tax_settings.update | fiscal_lock.create | fiscal_lock.toggle
    entity = db.Column(db.String(60), nullable=False)
    entity_id = db.Column(db.Integer, nullable=True)

    before_json = db.Column(db.JSON, nullable=True)
    after_json = db.Column(db.JSON, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)


_SETTING_FIELDS = ("country_code", "vat_enabled", "vat_rate", "tax_number", "seller_name", "zatca_qr_enabled")


def _setting_snapshot(setting) -> dict:
    return {f: getattr(setting, f, None) for f in _SETTING_FIELDS}


def _lock_snapshot(lock) -> dict:
    return {
        "name": lock.name,
        "start_date": lock.start_date.isoformat() if lock.start_date else None,
        "end_date": lock.end_date.isoformat() if lock.end_date else None,
        "is_locked": bool(lock.is_locked),
    }


def log_compliance_event(action: str, entity: str, entity_id, before: dict, after: dict) -> None:
    """يسجّل حدث تدقيق — لا يرفع أبداً حتى لو فشل التسجيل (لا يوقف العملية الرئيسية)."""
    try:
        from flask import current_app, g, has_request_context, request
        from flask_login import current_user

        if has_request_context():
            tenant_id = getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)
            user_id = getattr(current_user, "id", None)
            ip = (request.remote_addr or "")[:45] or None
        else:
            tenant_id, user_id, ip = None, None, None

        if not tenant_id:
            return

        db.session.add(ComplianceAuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action[:60],
            entity=entity[:60],
            entity_id=entity_id,
            before_json=before,
            after_json=after,
            ip_address=ip,
        ))
    except Exception as e:  # التدقيق لا يجب أن يكسر العملية
        try:
            from flask import current_app
            current_app.logger.warning(f"فشل تسجيل حدث تدقيق امتثال: {e}")
        except Exception:
            pass

