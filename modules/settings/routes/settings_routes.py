from flask import Blueprint, render_template, g, session, request, redirect, url_for, flash, session
from flask_login import login_required
from rbac.middleware.access_control import permission_required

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
# 🛡️ تحديث الحقول المسموحة والحرة فقط (محصن معماريًا ضد التلاعب)
# ------------------------------------------------------------
def update_company_profile_secure(tenant, form):
    # حقول حرة وآمنة تماماً للتعديل ولا تكسر أي علاقات أو جداول حسابية ومخزنية
    tenant.legal_name = form.get("legal_name")
    tenant.display_name = form.get("display_name")
    tenant.tax_id = form.get("tax_id")
    tenant.business_description = form.get("business_description")

    # ⛔ [ملاحظة أمنية]: تم استئصال وإلغاء استقبال حقول (العملة، الدولة، نوع الكيان، نموذج العمل، وحالات المخازن)
    # من هذه الدالة لضمان عدم تمرير قيم خبيثة أو عشوائية تضرب ثبات الجداول بعد التأسيس.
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
        pass

    settings = get_settings({
        "system_name": "ERP System",
        "language": "ar",
        "timezone": "Asia/Damascus",
    })
    return render_template("settings/general.html", settings=settings, tenant=tenant)


# ------------------------------------------------------------
# 🧬 صفحة إعدادات الشركة — ميثاق الـ DNA الفعلي الحقيقي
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
        # 1) تحديث الحقول الحرة والآمنة فقط (بدون تصفير وبدون استدعاء الـ LLM التدميري)
        update_company_profile_secure(tenant, request.form)

        flash("تم تحديث بيانات المنشأة بنجاح وأمان", "success")
        return redirect(url_for("settings.company"))

    # 🟢 GET — قراءة وفحص حالة الـ DNA الحقيقية من قاعدة البيانات
    dna = tenant.dna_json or {}
    
    # محاكاة ذكية لفحص السلامة المعمارية للتأكد من تطابق بيانات الـ Tenant مع ميثاق الـ DNA
    is_architecture_healthy = True
    if tenant.sector != dna.get("sector") or tenant.billing_model != dna.get("invoices", {}).get("billing_model"):
        # إذا تم كشف أي تلاعب أو اختلاف غير طبيعي بالخلفية
        is_architecture_healthy = False

    effects = {
        "is_healthy": is_architecture_healthy,
        "notes": ["ميثاق الـ DNA مستقر ومقفل للقرأة فقط حمايةً للبنية التحتية للمنشأة."]
    }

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
        pass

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
    setup_checks = []
    try:
        from flask_login import current_user
        tid = getattr(g, "current_tenant_id", None) or session.get("current_tenant_id") or getattr(current_user, "tenant_id", None)
        if tid is not None:
            tid = int(tid)
            checks_def = [
                ("المستودعات", "/warehouses/", "modules.warehouses.models.warehouses_model", "Warehouse"),
                ("الأصناف والمنتجات", "/items/", "modules.items.models.items_model", "Item"),
                ("العملاء", "/customers/", "modules.customers.models.customers_model", "Customer"),
                ("الموردون", "/suppliers/", "modules.suppliers.models.suppliers_model", "Supplier"),
                ("الموظفون", "/hr/employees", "modules.hr.models.hr_model", "Employee"),
            ]
            for label, href, mod_name, cls_name in checks_def:
                cnt = 0
                try:
                    mod = __import__(mod_name, fromlist=[cls_name])
                    cls = getattr(mod, cls_name)
                    cnt = cls.query.filter_by(tenant_id=tid).count()
                except Exception:
                    cnt = 0
                setup_checks.append({"label": label, "href": href, "count": cnt, "done": cnt > 0})
    except Exception:
        pass
    # يجب أن يكون return خارج try/except — كان داخل except فيعید None (خطأ 500) عند سلامة التنفيذ
    return render_template("settings/index.html", setup_checks=setup_checks)
