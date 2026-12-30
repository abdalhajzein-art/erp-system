# ============================================================
#   Tax Compliance, VAT Return & Fiscal Period Lock Routes
# ============================================================

from datetime import datetime
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from modules.tax_compliance.models.compliance_model import (
    COUNTRY_VAT_PRESETS,
    FiscalPeriodLock,
    TaxSetting,
)
from modules.pos.models.pos_model import PosSale
from modules.tenants.models.tenant_model import Tenant

compliance_bp = Blueprint(
    "tax_compliance",
    __name__,
    url_prefix="/compliance",
    template_folder="../templates",
)


def _tid():
    return getattr(g, "current_tenant_id", None) or getattr(current_user, "tenant_id", None)


@compliance_bp.route("/")
@login_required
def index():
    tenant_id = _tid()
    setting = TaxSetting.query.filter_by(tenant_id=tenant_id).first() if tenant_id else None
    tenant = db.session.get(Tenant, int(tenant_id)) if tenant_id else None
    locks = (
        FiscalPeriodLock.query.filter_by(tenant_id=tenant_id)
        .order_by(FiscalPeriodLock.start_date.desc())
        .all()
        if tenant_id
        else []
    )

    # حساب إقرار ضريبة القيمة المضافة (Output VAT) من مبيعات نقطة البيع
    vat_rate = float(setting.vat_rate or 0) if (setting and setting.vat_enabled) else 0.0
    pos_sales = PosSale.query.filter_by(tenant_id=tenant_id).all() if tenant_id else []
    gross_sales = sum(float(s.total or 0) for s in pos_sales)
    if vat_rate > 0:
        taxable_base = round(gross_sales / (1 + vat_rate / 100.0), 2)
        output_vat = round(gross_sales - taxable_base, 2)
    else:
        taxable_base = round(gross_sales, 2)
        output_vat = 0.0

    return render_template(
        "tax_compliance/index.html",
        setting=setting,
        tenant=tenant,
        presets=COUNTRY_VAT_PRESETS,
        locks=locks,
        vat_report={
            "rate": vat_rate,
            "gross_sales": round(gross_sales, 2),
            "taxable_base": taxable_base,
            "output_vat": output_vat,
            "sales_count": len(pos_sales),
        },
    )


@compliance_bp.route("/settings", methods=["POST"])
@login_required
def save_settings():
    tenant_id = _tid()
    if not tenant_id:
        flash("يرجى اختيار شركة أولاً.", "error")
        return redirect(url_for("tax_compliance.index"))

    setting = TaxSetting.query.filter_by(tenant_id=tenant_id).first()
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

    db.session.commit()
    flash("تم حفظ إعدادات الضريبة والفوترة الإلكترونية بنجاح.", "success")
    return redirect(url_for("tax_compliance.index"))


@compliance_bp.route("/locks/create", methods=["POST"])
@login_required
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

    db.session.add(FiscalPeriodLock(
        tenant_id=tenant_id,
        name=name[:120],
        start_date=sd,
        end_date=ed,
        is_locked=True,
        locked_by=current_user.id,
    ))
    db.session.commit()
    flash(f"تم قفل الفترة المحاسبية «{name}» — لن يُسمح بالترحيل بداخلها.", "success")
    return redirect(url_for("tax_compliance.index"))


@compliance_bp.route("/locks/<int:lock_id>/toggle", methods=["POST"])
@login_required
def toggle_lock(lock_id):
    tenant_id = _tid()
    lock = FiscalPeriodLock.query.filter_by(id=lock_id, tenant_id=tenant_id).first_or_404()
    lock.is_locked = not lock.is_locked
    db.session.commit()
    flash("تم تحديث حالة قفل الفترة المحاسبية.", "success")
    return redirect(url_for("tax_compliance.index"))
