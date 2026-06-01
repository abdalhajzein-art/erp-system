from extensions import db
from rbac.models.roles import Role
from rbac.models.rolepermissions import RolePermission
from rbac.models.permissions import Permission
from modules.tenants.models.tenant_model import Tenant
from rbac.models.users import User
from rbac.models.userroles import UserRole


# ============================================================
# INTERNAL HELPERS
# ============================================================

def _get_or_create_role(name, tenant_id, description=None):
    r = Role.query.filter_by(name=name, tenant_id=tenant_id).first()
    if r:
        return r

    r = Role(name=name, tenant_id=tenant_id, description=description)
    db.session.add(r)
    db.session.commit()
    return r


def _assign(role, codes):
    with db.session.no_autoflush:
        for code in codes:
            p = Permission.query.filter_by(code=code).first()
            if not p:
                continue

            exists = RolePermission.query.filter_by(
                role_id=role.id,
                permission_id=p.id
            ).first()

            if not exists:
                db.session.add(RolePermission(role_id=role.id, permission_id=p.id))


def _assign_by_prefix(role, prefixes):
    with db.session.no_autoflush:
        for p in Permission.query.all():
            if any(p.code.startswith(pref) for pref in prefixes):
                exists = RolePermission.query.filter_by(
                    role_id=role.id,
                    permission_id=p.id
                ).first()
                if not exists:
                    db.session.add(RolePermission(role_id=role.id, permission_id=p.id))


def _assign_views_only(role):
    with db.session.no_autoflush:
        for p in Permission.query.all():
            if (
                p.code.endswith(".view")
                or p.code.endswith("_view")
                or "report_view" in p.code
            ):
                exists = RolePermission.query.filter_by(
                    role_id=role.id,
                    permission_id=p.id
                ).first()
                if not exists:
                    db.session.add(RolePermission(role_id=role.id, permission_id=p.id))


# ============================================================
# MAIN FACTORY — CREATE ROLES FOR TENANT
# ============================================================

def create_roles_for_tenant(tenant):

    # -------------------------
    # إنشاء الأدوار
    # -------------------------
    owner = _get_or_create_role("Owner", tenant.id, "Company Owner")
    general_manager = _get_or_create_role("General Manager", tenant.id)

    sales_manager = _get_or_create_role("Sales Manager", tenant.id)
    sales_officer = _get_or_create_role("Sales Officer", tenant.id)

    procurement_manager = _get_or_create_role("Procurement Manager", tenant.id)
    procurement_officer = _get_or_create_role("Procurement Officer", tenant.id)

    warehouse_manager = _get_or_create_role("Warehouse Manager", tenant.id)
    warehouse_keeper = _get_or_create_role("Warehouse Keeper", tenant.id)

    accountant = _get_or_create_role("Accountant", tenant.id)
    hr = _get_or_create_role("HR", tenant.id)
    viewer = _get_or_create_role("Viewer", tenant.id)

    # -------------------------
    # OWNER — كل الصلاحيات
    # -------------------------
    with db.session.no_autoflush:
        for p in Permission.query.all():
            exists = RolePermission.query.filter_by(
                role_id=owner.id,
                permission_id=p.id
            ).first()
            if not exists:
                db.session.add(RolePermission(role_id=owner.id, permission_id=p.id))

    # -------------------------
    # GENERAL MANAGER
    # -------------------------
    gm_prefixes = [
        "customers.", "suppliers.",
        "items.", "warehouses.",
        "inventory.", "stock.",
        "expenses.", "notifications.",
        "dashboard.", "logs."
    ]
    _assign_by_prefix(general_manager, gm_prefixes)

    # -------------------------
    # SALES MANAGER
    # -------------------------
    _assign(sales_manager, [
        "sales_orders.view",
        "sales_orders.add",
        "sales_orders.edit",
        "sales_orders.update_items",
        "sales_orders.update_prices",
        "sales_orders.submit",
        "sales_orders.approve",
        "sales_orders.reject",
        "sales_orders.override_approval",
        "warehouses.view",
        "sales_orders.return",
        "sales_orders.close",
        "sales_orders.reopen",
        "customers.view",
        "items.view",
        "dashboard.view",
    ])

    # -------------------------
    # SALES OFFICER
    # -------------------------
    _assign(sales_officer, [
        "sales_orders.view",
        "sales_orders.add",
        "sales_orders.edit",
        "sales_orders.update_items",
        "sales_orders.update_prices",
        "sales_orders.submit",
        "customers.view",
        "items.view",
        "warehouses.view",
    ])

    # -------------------------
    # PROCUREMENT MANAGER
    # -------------------------
    _assign(procurement_manager, [
        "purchase_orders.view",
        "purchase_orders.approve",
        "purchase_orders.reject",
        "suppliers.view",
        "items.view",
        "dashboard.view",
    ])

    # -------------------------
    # PROCUREMENT OFFICER
    # -------------------------
    _assign(procurement_officer, [
        "purchase_orders.view",
        "purchase_orders.add",
        "purchase_orders.edit",
        "purchase_orders.submit",
        "suppliers.view",
        "items.view",
        "warehouses.view",
    ])

    # -------------------------
    # WAREHOUSE MANAGER
    # -------------------------
    _assign(warehouse_manager, [
        "stock.view",
        "stock.adjust",
        "stock.correct",
        "stock.transfer",
        "stock.movement",
        "purchase_orders.receive",
        "sales_orders.view",
        "purchase_orders.view",
        "sales_orders.ship",
        "sales_orders.manage_delivery",
        "sales_orders.return",
        "sales_orders.close",
        "inventory.report_view",
        "inventory.view",
        "warehouses.view",
    ])

    # -------------------------
    # WAREHOUSE KEEPER
    # -------------------------
    _assign(warehouse_keeper, [
        "stock.view",
        "items.view",
        "inventory.view",
        "warehouses.view",
        "warehouse.pick",
        "warehouse.pack",
        "warehouse.scan",
        "warehouse.putaway",
        "warehouse.count",
        "sales_orders.ship",
        "sales_orders.manage_delivery",
    ])

    # -------------------------
    # ACCOUNTANT
    # -------------------------
    _assign_by_prefix(accountant, ["expenses.", "financial.", "reports.financial"])

    # -------------------------
    # HR
    # -------------------------
    _assign_by_prefix(hr, ["employees.", "attendance.", "payroll."])

    # -------------------------
    # VIEWER
    # -------------------------
    _assign_views_only(viewer)

    db.session.commit()

    return {
        "owner": owner,
        "general_manager": general_manager,
        "sales_manager": sales_manager,
        "sales_officer": sales_officer,
        "procurement_manager": procurement_manager,
        "procurement_officer": procurement_officer,
        "warehouse_manager": warehouse_manager,
        "warehouse_keeper": warehouse_keeper,
        "accountant": accountant,
        "hr": hr,
        "viewer": viewer,
    }


# ============================================================
# CREATE COMPANY — MULTI‑TENANT (FINAL VERSION بدون أي استدعاء LLM ثقيل)
# ============================================================

import requests
from extensions import db
from modules.tenants.models.tenant_model import Tenant
from rbac.models.users import User
from rbac.models.userroles import UserRole



# ------------------------------------------------------------
# (اختياري لاحقًا) تحليل الشركة عبر LLM — لا يُستدعى تلقائيًا
# ------------------------------------------------------------
def analyze_company_with_llm(tenant):
    """
    هذه الدالة لا تُستدعى داخل create_company.
    خليها لزر مستقل "تحليل بالذكاء الاصطناعي" إذا حبيت لاحقًا.
    """
    url = "https://erp-llm-proxy.abd-alhajzein.workers.dev"

    prompt = f"""
    حلّل الشركة التالية:

    الاسم القانوني: {tenant.legal_name}
    الاسم التجاري: {tenant.display_name}
    نوع الكيان: {tenant.entity_type}
    الدولة: {tenant.country}
    العملة: {tenant.currency}
    الرقم الضريبي: {tenant.tax_id}

    وصف العمل:
    {tenant.business_description}

    نموذج العمل: {tenant.business_model}
    مسار العمل: {tenant.business_path}

    هل لديها مخزون؟ {tenant.has_inventory}
    هل تقدم خدمات؟ {tenant.has_services}
    هل تحتاج POS؟ {tenant.needs_pos}
    هل تحتاج CRM؟ {tenant.needs_crm}
    هل تحتاج HR؟ {tenant.needs_hr}

    المطلوب:
    - تحليل شامل لطبيعة الشركة
    - تحديد نقاط القوة
    - تحديد نقاط الضعف
    - اقتراحات لتحسين نموذج العمل
    - توصيات تشغيلية مناسبة للقطاع
    """

    try:
        resp = requests.post(url, json={"prompt": prompt}, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return data.get("text", "⚠ لم يتم استلام تحليل من LLM")
    except Exception as e:
        return f"⚠ فشل تحليل الشركة عبر LLM: {e}"


# ------------------------------------------------------------
# إنشاء شركة جديدة بدون أي استدعاء LLM أثناء العملية
# ------------------------------------------------------------
def create_company(form):

    # -----------------------------------
    # 1) قراءة الحقول
    # -----------------------------------
    legal_name = form["legal_name"]
    display_name = form["display_name"]
    entity_type = form["entity_type"]
    country = form["country"]
    currency = form["currency"]
    tax_id = form.get("tax_id")

    business_description = form["business_description"]
    business_path = form.get("business_path")
    business_model = form["business_model"]

    has_inventory = form["has_inventory"] == "yes"
    has_services = form["has_services"] == "yes"
    needs_pos = form["needs_pos"] == "yes"
    needs_crm = form["needs_crm"] == "yes"
    needs_hr = form["needs_hr"] == "yes"

    owner_email = form["owner_email"]
    owner_password = form["owner_password"]

    # -----------------------------------
    # 2) إنشاء Tenant جديد (بدون LLM)
    # -----------------------------------
    tenant = Tenant(
        legal_name=legal_name,
        display_name=display_name,
        entity_type=entity_type,
        country=country,
        currency=currency,
        tax_id=tax_id,

        business_description=business_description,
        business_path=business_path,
        business_model=business_model,

        has_inventory=has_inventory,
        has_services=has_services,
        needs_pos=needs_pos,
        needs_crm=needs_crm,
        needs_hr=needs_hr,

        # نبدأ بإعدادات فارغة، ونملأها تدريجيًا
        settings_json=MutableDict.as_mutable({})
    )

    db.session.add(tenant)
    db.session.commit()

    # ============================================================
    # 2.5) DNA / PROFILES — بدون LLM داخل الـ Request
    # ============================================================
    # مبدئيًا نخزن placeholder فقط، ونخلي التوليد الذكي لزر مستقل لاحقًا
    tenant.update_settings(
        dna={},
        customer_profile=[],
        supplier_profile=[],
        customer_ui_profile=[],
        supplier_ui_profile=[],
        item_ui_profile=[],
        reports_profile={},
        workflows={},
        merged_sectors=[]
    )

    # ============================================================
    # 2.6) LLM ANALYSIS — نعلّمه كـ "pending" فقط
    # ============================================================
    tenant.update_settings(
        llm_analysis="pending"  # زر مستقل لاحقًا يشغّل analyze_company_with_llm(tenant)
    )

    db.session.commit()

    # -----------------------------------
    # 3) إنشاء Owner User
    # -----------------------------------
    owner_user = User(
        email=owner_email,
        tenant_id=tenant.id,
        is_active=True,
        is_owner=True
    )
    owner_user.set_password(owner_password)

    db.session.add(owner_user)
    db.session.commit()

    # -----------------------------------
    # 4) إنشاء الأدوار وربط Owner بالدور Owner
    # -----------------------------------
    roles = create_roles_for_tenant(tenant)
    owner_role = roles["owner"]

    db.session.add(UserRole(user_id=owner_user.id, role_id=owner_role.id))
    db.session.commit()

    return tenant