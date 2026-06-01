from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from rbac.middleware.access_control import permission_required

# توليد البروفايلات الذكية
from core.profiles.generator import generate_profiles

# استخراج وتحليل الـ DNA
from core.dna.extract_dna import extract_dna

# إعدادات النظام العامة
from modules.settings.services.services import (
    get_setting,
    set_setting,
    get_settings,
    set_settings,
)

from modules.tenants.models.tenant_model import Tenant
from extensions import db


bp = Blueprint(
    "settings",
    __name__,
    url_prefix="/settings",
    template_folder="../templates/settings",
    static_folder="../static/settings"
)


# ------------------------------------------------------------
# تحديث الحقول الأساسية للشركة (بدون أي ذكاء)
# ------------------------------------------------------------
def update_company_profile(tenant, form):
    tenant.legal_name = form.get("legal_name")
    tenant.display_name = form.get("display_name")
    tenant.entity_type = form.get("entity_type")
    tenant.country = form.get("country")
    tenant.currency = form.get("currency")
    tenant.tax_id = form.get("tax_id")

    tenant.business_description = form.get("business_description")
    tenant.business_model = form.get("business_model")
    tenant.business_path = form.get("business_path")

    tenant.has_inventory = form.get("has_inventory") == "yes"
    tenant.has_services = form.get("has_services") == "yes"
    tenant.needs_pos = form.get("needs_pos") == "yes"
    tenant.needs_crm = form.get("needs_crm") == "yes"
    tenant.needs_hr = form.get("needs_hr") == "yes"

    db.session.commit()


# ------------------------------------------------------------
# صفحة الإعدادات العامة
# ------------------------------------------------------------
@bp.route("/general", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def general():

    tenant = Tenant.get_current()

    if request.method == "POST":
        ...

    settings = get_settings({
        "system_name": "ERP System",
        "language": "ar",
        "timezone": "Asia/Damascus",
    })

    return render_template("settings/general.html", settings=settings, tenant=tenant)


# ------------------------------------------------------------
# صفحة إعدادات الشركة — DNA + Profiles
# ------------------------------------------------------------
@bp.route("/company", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def company():

    tenant = Tenant.get_current()

    if not tenant:
        flash("لا يمكن تحديد الشركة الحالية", "error")
        return redirect("/")

    if request.method == "POST":

        # 1) تحديث الحقول الأساسية
        update_company_profile(tenant, request.form)

        # 2) استخراج الـ DNA من الوصف
        description = request.form.get("business_description", "") or ""
        dna = extract_dna(description)

        # 🔥 إصلاح sub_sector إذا كان dict
        if isinstance(dna.get("sub_sector"), dict):
            dna["sub_sector"] = dna["sub_sector"].get("value")

        # 🔥 sub_sectors → اختيار أول sub_sector
        if isinstance(dna.get("sub_sectors"), list) and dna["sub_sectors"]:
            dna["sub_sector"] = dna["sub_sectors"][0]

        # 🔥 تحديث القطاع/sub_sector داخل tenant (المكان الصحيح 100%)
        tenant.sector = dna.get("sector")
        tenant.sub_sector = dna.get("sub_sector")

        # 3) effects لم تعد موجودة → نخليها فاضية
        effects = {}
        dna["effects"] = effects

        # 4) حفظ الـ DNA داخل tenant
        tenant.dna_json = dna

        # 5) دمج الـ DNA داخل settings_json
        tenant.update_settings(dna=dna)

        # 6) توليد البروفايلات الذكية من الـ DNA
        profiles = generate_profiles(dna)

        # 7) دمج البروفايلات داخل settings_json بدون حذف القديم
        tenant.update_settings(**profiles)

        # 8) تحديث الحقول الأساسية داخل tenant
        tenant.inventory_type = dna.get("inventory", {}).get("type")
        tenant.billing_model = dna.get("invoices", {}).get("billing_model")
        tenant.customer_types = dna.get("customers", {}).get("types", [])
        tenant.item_types = dna.get("items", {}).get("types", [])

        db.session.commit()

        # 9) تحديث الجلسة
        from flask import session
        session["current_tenant_id"] = tenant.id
        session.modified = True

        flash("تم تحديث بيانات الشركة", "success")
        return redirect(url_for("settings.company"))

    # GET
    dna = tenant.dna_json or {}
    effects = dna.get("effects", {})

    return render_template("settings/company.html", tenant=tenant, dna=dna, effects=effects)


# ------------------------------------------------------------
# صفحة الأمان
# ------------------------------------------------------------
@bp.route("/security", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def security():

    tenant = Tenant.get_current()

    if request.method == "POST":
        ...

    settings = get_settings({
        "password_min_length": "8",
        "session_timeout": "30",
        "max_login_attempts": "5",
    })

    return render_template("settings/security.html", settings=settings, tenant=tenant)


# ------------------------------------------------------------
# صفحة الإشعارات
# ------------------------------------------------------------
@bp.route("/notifications", methods=["GET", "POST"])
@login_required
@permission_required("settings.edit")
def notifications():

    if request.method == "POST":
        data = {
            "notify_email": request.form.get("notify_email"),
            "notify_enabled": request.form.get("notify_enabled"),
            "notify_sound": request.form.get("notify_sound"),
        }

        set_settings(data)

        flash("تم تحديث إعدادات الإشعارات", "success")
        return redirect(url_for("settings.notifications"))

    settings = get_settings({
        "notify_email": "",
        "notify_enabled": "off",
        "notify_sound": "default",
    })

    return render_template("settings/notifications.html", settings=settings)


@bp.route("/")
@login_required
@permission_required("settings.view")
def index():
    return render_template("settings/index.html")