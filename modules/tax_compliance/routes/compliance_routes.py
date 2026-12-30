# ============================================================
#   Tax Compliance — VAT Return, ZATCA, Fiscal Locks, Integrity Chain, Audit
#
#   الصلاحيات:
#     compliance.view   → الإقرار الضريبي، حالة السلسلة، سجل التدقيق، تصدير CSV
#     compliance.manage → إعدادات الضريبة، قفل/فتح الفترات
#   كل تغيير يُسجَّل في سجل التدقيق (من، متى، ماذا تغيّر).
# ============================================================

from datetime import date, datetime

from flask import Blueprint, Response, flash, g, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from rbac.middleware.access_control import permission_required
from modules.tax_compliance.models.compliance_model import (
    COUNTRY_VAT_PRESETS,
    ComplianceAuditLog,
    FiscalPeriodLock,
    TaxSetting,
    _lock_snapshot,
    _setting_snapshot,
    log_compliance_event,
)
from modules.tax_compliance.services import vat_engine
from modules.tax_compliance.services.fiscal_chain import verify_chain
from modules.tenants.models.tenant_model import Tenant

compliance_bp = Blueprint(
    "tax_compliance",
    __name__,
    url_prefix="/compliance",
    template_folder="../templates",
)

_SOURCE_LABELS = {"pos_sale": "نقطة بيع", "sales_order": "أمر بيع", "purchase_order": "أمر شراء"}


def _tid():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


def _resolve_period():
    """يفك معاملات الفترة: from/to مخصصة، وإلا period = month|quarter|year"""
    today = date.today()
    date_from = vat_engine._parse_date(request.args.get("from"), None) if request.args.get("from") else None
    date_to = vat_engine._parse_date(request.args.get("to"), None) if request.args.get("to") else None
    period = (request.args.get("period") or "month").strip().lower()
    if date_from and date_to:
        if date_to < date_from:
            date_from, date_to = date_to, date_from
        return date_from, date_to, "custom"
    if period not in ("month", "quarter", "year"):
        period = "month"
    start, end = vat_engine.resolve_period(today, period)
    return start, end, period


def _tax_setting(tenant_id):
    setting = TaxSetting.query.filter_by(tenant_id=tenant_id).first() if tenant_id else None
    vat_enabled = bool(setting and setting.vat_enabled)
    vat_rate = float(setting.vat_rate or 0) if vat_enabled else 0.0
    return setting, vat_enabled, vat_rate


@compliance_bp.route("/")
@login_required
@permission_required("compliance.view")
def index():
    tenant_id = _tid()
    setting, vat_enabled, vat_rate = _tax_setting(tenant_id)
    tenant = db.session.get(Tenant, int(tenant_id)) if tenant_id else None
    locks = (
        FiscalPeriodLock.query.filter_by(tenant_id=tenant_id)
        .order_by(FiscalPeriodLock.start_date.desc())
        .all()
        if tenant_id
        else []
    )
    audit_logs = (
        ComplianceAuditLog.query.filter_by(tenant_id=tenant_id)
        .order_by(ComplianceAuditLog.created_at.desc())
        .limit(30)
        .all()
        if tenant_id
        else []
    )

    date_from, date_to, period = _resolve_period()
    vat_return = (
        vat_engine.compute_vat_return(tenant_id, date_from, date_to, vat_enabled, vat_rate)
        if tenant_id
        else vat_engine.VatReturn(date_from=date_from, date_to=date_to, vat_rate=vat_rate)
    )
    chain = verify_chain(tenant_id) if tenant_id else None
    today_locked = any(
        lk.is_locked and lk.start_date <= date.today() <= lk.end_date for lk in locks
    )

    rows = [
        (line, "out", _SOURCE_LABELS.get(line.source, line.source))
        for line in vat_return.output_lines
    ] + [
        (line, "in", _SOURCE_LABELS.get(line.source, line.source))
        for line in vat_return.input_lines
    ]

    return render_template(
        "tax_compliance/index.html",
        setting=setting,
        tenant=tenant,
        presets=COUNTRY_VAT_PRESETS,
        locks=locks,
        audit_logs=audit_logs,
        vat_return=vat_return,
        rows=rows,
        chain=chain,
        period=period,
        date_from=date_from,
        date_to=date_to,
        today_locked=today_locked,
    )


@compliance_bp.route("/settings", methods=["POST"])
@login_required
@permission_required("compliance.manage")
def save_settings():
    tenant_id = _tid()
    if not tenant_id:
        flash("يرجى اختيار شركة أولاً.", "error")
        return redirect(url_for("tax_compliance.index"))

    setting = TaxSetting.query.filter_by(tenant_id=tenant_id).first()
    before = _setting_snapshot(setting) if setting else None
    if not setting:
        setting = TaxSetting(tenant_id=tenant_id)
        db.session.add(setting)

    country_code = (request.form.get("country_code") or "SA").upper()
    if country_code not in COUNTRY_VAT_PRESETS:
        country_code = "OTHER"

    setting.country_code = country_code
    setting.vat_enabled = request.form.get("vat_enabled") in ("on", "true", "1")
    rate_in = request.form.get("vat_rate", type=float)
    setting.vat_rate = max(0.0, rate_in) if rate_in is not None else COUNTRY_VAT_PRESETS[country_code]["rate"]
    setting.tax_number = (request.form.get("tax_number") or "").strip()[:80]
    setting.seller_name = (request.form.get("seller_name") or "").strip()[:200]
    setting.zatca_qr_enabled = request.form.get("zatca_qr_enabled") in ("on", "true", "1")

    log_compliance_event("tax_settings.update", "TaxSetting", tenant_id, before, _setting_snapshot(setting))
    db.session.commit()
    flash("تم حفظ إعدادات الضريبة والفوترة الإلكترونية بنجاح.", "success")
    return redirect(url_for("tax_compliance.index"))


@compliance_bp.route("/locks/create", methods=["POST"])
@login_required
@permission_required("compliance.manage")
def create_lock():
    tenant_id = _tid()
    if not tenant_id:
        flash("يرجى اختيار شركة أولاً.", "error")
        return redirect(url_for("tax_compliance.index"))

    name = (request.form.get("name") or "").strip()
    start_s = (request.form.get("start_date") or "").strip()
    end_s = (request.form.get("end_date") or "").strip()
    try:
        sd = datetime.strptime(start_s, "%Y-%m-%d").date()
        ed = datetime.strptime(end_s, "%Y-%m-%d").date()
    except ValueError:
        flash("تاريخ البداية أو النهاية غير صحيح.", "error")
        return redirect(url_for("tax_compliance.index"))

    if ed < sd or not name:
        flash("تأكد من اسم الفترة وأن تاريخ النهاية لا يسبق البداية.", "error")
        return redirect(url_for("tax_compliance.index"))

    lock = FiscalPeriodLock(
        tenant_id=tenant_id,
        name=name[:120],
        start_date=sd,
        end_date=ed,
        is_locked=True,
        locked_by=current_user.id,
    )
    db.session.add(lock)
    db.session.flush()
    log_compliance_event("fiscal_lock.create", "FiscalPeriodLock", lock.id, None, _lock_snapshot(lock))
    db.session.commit()
    flash(f"تم قفل الفترة المحاسبية «{name}» — لن يُسمح بالترحيل بداخلها.", "success")
    return redirect(url_for("tax_compliance.index"))


@compliance_bp.route("/locks/<int:lock_id>/toggle", methods=["POST"])
@login_required
@permission_required("compliance.manage")
def toggle_lock(lock_id):
    tenant_id = _tid()
    lock = FiscalPeriodLock.query.filter_by(id=lock_id, tenant_id=tenant_id).first_or_404()
    before = _lock_snapshot(lock)
    lock.is_locked = not lock.is_locked
    log_compliance_event("fiscal_lock.toggle", "FiscalPeriodLock", lock.id, before, _lock_snapshot(lock))
    db.session.commit()
    flash("تم تحديث حالة قفل الفترة المحاسبية.", "success")
    return redirect(url_for("tax_compliance.index"))


@compliance_bp.route("/vat/export.csv")
@login_required
@permission_required("compliance.view")
def export_vat_csv():
    tenant_id = _tid()
    if not tenant_id:
        return redirect(url_for("tax_compliance.index"))
    _, vat_enabled, vat_rate = _tax_setting(tenant_id)
    date_from, date_to, _ = _resolve_period()
    report = vat_engine.compute_vat_return(tenant_id, date_from, date_to, vat_enabled, vat_rate)
    return Response(
        vat_engine.vat_return_csv(report),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=vat_return_{date_from}_{date_to}.csv"},
    )


@compliance_bp.route("/chain/verify")
@login_required
@permission_required("compliance.view")
def chain_status():
    tenant_id = _tid()
    if not tenant_id:
        return jsonify({"ok": False, "error": "لا توجد شركة محددة"}), 400
    return jsonify(verify_chain(tenant_id).to_dict())
