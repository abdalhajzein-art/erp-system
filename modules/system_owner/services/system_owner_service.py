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
#   CREATE COMPANY — النسخة الكلاسيكية (نموذج مباشر)
# ============================================================

def create_company(form):
    """
    إنشاء شركة من النموذج الكلاسيكي (POST /companies/create).
    كان هذا المسار مستورداً لدالة غير موجودة فينسهار — هذه الدالة
    تُنشئ الشركة ومالكها بالمنطق السليم: مالك الشركة يحمل دور Owner
    داخل شركته، ولا يحمل علم is_owner (المخصص لمالك المنصة فقط).
    """
    import secrets

    tenant = Tenant(
        legal_name=form.get("legal_name"),
        display_name=form.get("display_name"),
        entity_type=form.get("entity_type") or "company",
        country=form.get("country") or "SY",
        currency=form.get("currency") or "SYP",
        tax_id=form.get("tax_id"),

        business_description=form.get("business_description"),
        business_path=form.get("business_path"),
        business_model=form.get("business_model") or "غير محدد",

        has_inventory=form.get("has_inventory") in ("on", "true", "True"),
        has_services=form.get("has_services") in ("on", "true", "True"),
        needs_pos=form.get("needs_pos") in ("on", "true", "True"),
        needs_crm=form.get("needs_crm") in ("on", "true", "True"),
        needs_hr=form.get("needs_hr") in ("on", "true", "True"),

        settings_json={"llm_analysis": "pending"},
    )

    db.session.add(tenant)
    db.session.commit()

    owner_email = (form.get("owner_email") or "").strip().lower()
    base_username = owner_email.split("@")[0] or f"owner-{tenant.id}"
    username = base_username
    suffix = 1
    while User.query.filter_by(username=username).first() is not None:
        username = f"{base_username}{suffix}"
        suffix += 1

    owner_user = User(
        username=username,
        name=form.get("owner_name") or f"مالك ({form.get('display_name')})",
        email=owner_email,
        tenant_id=tenant.id,
        is_active=True,
        is_owner=False,  # مالك شركة، لا مالك منصة
    )
    owner_user.set_password(form.get("owner_password") or secrets.token_urlsafe(16))

    db.session.add(owner_user)
    db.session.commit()

    roles = create_roles_for_tenant(tenant)
    owner_role = roles["owner"]

    db.session.add(UserRole(user_id=owner_user.id, role_id=owner_role.id))
    db.session.commit()

    return tenant


# ============================================================
# COMPANY BUILDER — NEW STRATEGY (FIXED + FINAL VERSION)
# ============================================================

from flask import jsonify, session
from extensions import db
from modules.tenants.models.tenant_model import Tenant
from rbac.models.users import User
from rbac.models.userroles import UserRole
from sqlalchemy.ext.mutable import MutableDict

# محمّل KG الموحّد: لم يعد لهذا الملف محمّل خاص به (كان ثالث ثلاثة محمّلات لذات الملفات)
from core.dna.context import build_dna_record, scrub_credentials
from core.dna.sector_profile import get_sector_profile, load_sector_index


# ------------------------------------------------------------
# 1) API — خطوة واحدة من الـ Builder
# ------------------------------------------------------------
def company_builder_step(payload):

    step = payload.get("step")
    value = payload.get("value")
    state = payload.get("state", {})

    # خطوات معروفة فقط — أي شيء آخر كان يُرجع None ويفجّر 500
    VALID_STEPS = {"start", "sector", "sub_sector", "business_model", "capabilities"}
    if step not in VALID_STEPS:
        return jsonify({
            "success": False,
            "message": f"خطوة غير معروفة: {step}"
        }), 400

    # --------------------------------------------------------
    # START — عرض القطاعات
    # --------------------------------------------------------
    if step == "start":
        sector_index = load_sector_index()  # dict

        options = []
        for key, s in sector_index.items():
            if s.get("enabled", True):
                options.append({
                    "label": s["name_ar"],
                    "value": s["code"],
                    "icon": s.get("icon", "⬤")
                })

        return jsonify({
            "state": state,
            "dna_preview": {},
            "next_step": {
                "name": "sector",
                "type": "options",
                "options": options
            }
        })

    # --------------------------------------------------------
    # اختيار القطاع → نعرض sub_sectors
    # --------------------------------------------------------
    if step == "sector":
        state["sector"] = value

        # KG عبر المحمّل الموحّد (المخزّن مؤقتاً)؛ قطاع غير معروف يُرجع قائمة فارغة بدل 500
        kg = get_sector_profile(value)
        sub_sectors = kg.get("sub_sectors", []) or []

        options = []
        for ss in sub_sectors:
            label = ss.get("label_ar") or ss.get("label") or ss.get("value") or "بدون اسم"
            val = ss.get("value") or ss.get("label") or label

            options.append({
                "label": label,
                "value": val,
                "icon": ss.get("icon", "⬤")
            })

        return jsonify({
            "state": state,
            "dna_preview": state,
            "next_step": {
                "name": "sub_sector",
                "type": "options",
                "options": options
            }
        })

    # --------------------------------------------------------
    # اختيار sub_sector → نعرض business model
    # --------------------------------------------------------
    if step == "sub_sector":
        state["sub_sector"] = value

        options = [
            {"label": "بيع منتجات", "value": "products", "icon": "📦"},
            {"label": "خدمات", "value": "services", "icon": "🛠️"},
            {"label": "مشاريع", "value": "projects", "icon": "🏗️"},
            {"label": "هجين", "value": "hybrid", "icon": "⚡"},
        ]

        return jsonify({
            "state": state,
            "dna_preview": state,
            "next_step": {
                "name": "business_model",
                "type": "options",
                "options": options
            }
        })

    # --------------------------------------------------------
    # اختيار business model → نعرض الموديولات المتوفرة فعلياً
    # --------------------------------------------------------
    if step == "business_model":
        state["business_model"] = value

        # 🌟 الخيارات هنا تظهر موديولاتك الحقيقية والمدعومة بنظامك الفعلي
        options = [
            {"label": "إدارة المخازن والمخزون", "value": "inventory", "icon": "📦"},
            {"label": "نقطة البيع السريعة (POS)", "value": "pos", "icon": "🖥️"},
            {"label": "إدارة المبيعات والطلبات", "value": "sales_orders", "icon": "🧾"},
            {"label": "إدارة العملاء وطلباتهم", "value": "customers", "icon": "👥"},
            {"label": "إدارة الموردين والمشتريات", "value": "suppliers", "icon": "🧑‍💼"},
            {"label": "الشحن والتسليم", "value": "shipments", "icon": "🚚"},
            {"label": "الموارد البشرية والرواتب", "value": "hr", "icon": "🧑‍💻"},
        ]

        return jsonify({
            "state": state,
            "dna_preview": state,
            "next_step": {
                "name": "capabilities",
                "type": "options",
                "options": options
            }
        })

    # --------------------------------------------------------
    # اختيار capability واحدة (تتراكم)
    # --------------------------------------------------------
    if step == "capabilities":
        caps = state.get("capabilities", [])
        if value not in caps:
            caps.append(value)
        state["capabilities"] = caps

        # إذا اختار المستخدم موديولين أو أكثر نعتبره جاهزاً للخطوة الختامية
        if len(caps) >= 2:
            return jsonify({
                "state": state,
                "dna_preview": state,
                "next_step": {
                    "type": "done"
                }
            })

        options = [
            {"label": "إدارة المخازن والمخزون", "value": "inventory", "icon": "📦"},
            {"label": "إدارة المبيعات والطلبات", "value": "sales_orders", "icon": "🧾"},
            {"label": "إدارة العملاء وطلباتهم", "value": "customers", "icon": "👥"},
            {"label": "إدارة الموردين والمشتريات", "value": "suppliers", "icon": "🧑‍💼"},
        ]

        return jsonify({
            "state": state,
            "dna_preview": state,
            "next_step": {
                "name": "capabilities",
                "type": "options",
                "options": options
            }
        })


# ------------------------------------------------------------
# 2) API — إنهاء وإنشاء الشركة فعليًا بالبيانات الحقيقية
# ------------------------------------------------------------

def _derive_dna_profile(state):
    """
    يحوّل اختيارات معالج الـ DNA (القطاع + نموذج العمل + القدرات)
    إلى قائمة active_modules فعلية وقاموس تسميات terminology خاص بالقطاع.
    """
    sector = (state.get("sector") or "").strip().lower()
    business_model = (state.get("business_model") or "").strip().lower()
    caps = set(state.get("capabilities") or [])

    # الأساس المالي المشترك لكل شركة
    modules = {"expenses", "accounting"}
    terminology = {}

    # قوالب القطاعات (تطابق أكواد sector_index.json)
    if sector == "restaurant":
        modules.update({"pos", "items", "inventory", "customers", "suppliers"})
        terminology = {
            "nav.items": "الأطباق والوجبات",
            "nav.pos": "كاشير الطلبات",
            "nav.customers": "الزبائن",
            "nav.inventory_hub": "مخزون المطبخ",
        }
    elif sector in {"retail", "pharmacy", "beauty", "hospitality"}:
        modules.update({"pos", "items", "inventory", "customers", "suppliers"})
        if sector == "pharmacy":
            terminology = {
                "nav.items": "الأدوية والمستحضرات",
                "nav.pos": "كاشير الصيدلية",
                "nav.customers": "المرضى والعملاء",
            }
        elif sector == "hospitality":
            terminology = {
                "nav.customers": "النزلاء",
                "nav.items": "الخدمات والغرف",
            }
    elif sector in {"healthcare", "medical"}:
        modules.update({"customers", "pos", "items", "inventory", "hr"})
        terminology = {
            "nav.customers": "المرضى",
            "nav.items": "الخدمات والمواد الطبية",
            "nav.pos": "الاستقبال والفوترة",
        }
    elif sector in {"services", "professional", "tech", "media", "education", "finance", "insurance", "nonprofit"}:
        modules.update({"customers", "sales_orders", "hr"})
        if sector == "education":
            terminology = {"nav.customers": "الطلاب وأولياء الأمور"}
    elif sector in {"trade", "wholesale", "electronics", "automotive", "manufacturing", "agriculture", "cold_storage", "water_filters", "construction", "logistics"}:
        modules.update({"customers", "suppliers", "items", "inventory", "sales_orders", "purchase_orders", "shipments"})
        if sector in {"trade", "electronics", "automotive"}:
            modules.add("pos")
    else:
        modules.update({"customers", "items", "sales_orders"})

    # احترام نموذج العمل
    if business_model == "products":
        modules.update({"items", "inventory"})
    elif business_model == "services":
        modules.add("customers")
        if "inventory" not in caps:
            modules.discard("inventory")
        if "pos" not in caps and sector not in {"restaurant", "pharmacy", "beauty", "healthcare", "medical", "hospitality"}:
            modules.discard("pos")
    elif business_model == "projects":
        modules.update({"customers", "suppliers", "purchase_orders", "hr"})

    # دمج القدرات التي اختارها المستخدم صراحةً
    if "inventory" in caps:
        modules.update({"items", "inventory"})
    if "sales_orders" in caps:
        modules.update({"customers", "sales_orders"})
    if "customers" in caps:
        modules.add("customers")
    if "suppliers" in caps:
        modules.update({"suppliers", "purchase_orders"})
    if "pos" in caps:
        modules.add("pos")
    if "shipments" in caps:
        modules.add("shipments")
    if "hr" in caps:
        modules.add("hr")

    return sorted(modules), terminology


def company_builder_finalize(state):
    """
    تأسيس شركة جديدة + حساب مالكها.
    هذه نقطة عامة (بدون توثيق) — يجب أن تكون صارمة: تحقق كامل من
    المدخلات، منع التكرار، ورسائل عربية واضحة بدل تسريب أخطاء SQL.
    """
    import re

    company_name = (state.get("display_name") or "").strip()
    owner_email = (state.get("owner_email") or "").strip().lower()
    owner_password = state.get("owner_password") or ""

    # ---------- التحقق من المدخلات ----------
    if not company_name:
        return jsonify({"success": False, "message": "الاسم التجاري للمنشأة مطلوب"}), 400

    if not owner_email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", owner_email):
        return jsonify({"success": False, "message": "البريد الإلكتروني للمدير غير صالح"}), 400

    if len(owner_password) < 8:
        return jsonify({"success": False, "message": "كلمة السر يجب أن تكون 8 أحرف على الأقل"}), 400

    # ---------- منع التكرار قبل أي كتابة ----------
    existing = User.query.filter_by(email=owner_email).first()
    if existing:
        return jsonify({"success": False, "message": "هذا البريد مسجل مسبقاً — يرجى تسجيل الدخول أو استخدام بريد آخر"}), 409

    active_modules, terminology = _derive_dna_profile(state)
    caps = set(state.get("capabilities") or [])

    # ------------------------------------------------------------
    # 🧬 حقيقة الـ DNA تُكتب هنا مرة واحدة عند التأسيس:
    #   sector / sub_sector  → الأعمدة (كانت لا تُكتب بأي مسار)
    #   dna_json             → السجل المطبّع (الهوية فقط؛ الحقول تُشتق من KG عند القراءة)
    # شركة بلا قطاع مختار تبقى أعمدتها NULL — لا يُختلق لها قطاع "عام".
    # ------------------------------------------------------------
    sector_code = str(state.get("sector") or "").strip().lower()
    sub_sector_code = str(state.get("sub_sector") or "").strip().lower()
    dna_record = None
    if sector_code:
        dna_record = build_dna_record(
            sector=sector_code,
            sub_sector=sub_sector_code,
            business_model=state.get("business_model"),
            capabilities=caps,
            active_modules=active_modules,
            terminology=terminology,
        )

    tenant = Tenant(
        legal_name=state.get("legal_name") or company_name,
        display_name=company_name,
        entity_type="company",
        country=state.get("country") or "SY",
        currency=state.get("currency") or "SYP",
        tax_id=state.get("tax_id"),

        business_description=state.get("business_description"),
        business_path=state.get("sector"),
        business_model=state.get("business_model") or "غير محدد",
        sector=sector_code or None,
        sub_sector=(sub_sector_code or None) if sector_code else None,
        dna_json=dna_record,

        has_inventory="inventory" in active_modules,
        has_services=(state.get("business_model") == "services"),
        needs_pos="pos" in active_modules,
        needs_crm="customers" in active_modules,
        needs_hr=("hr" in active_modules or "hr" in caps),

        active_modules=active_modules,
        terminology=terminology or None,

        settings_json={
            # حالة المعالج متوافقة مع الشاشات القديمة — لكن بلا أي بيانات اعتماد:
            # كانت كلمة مرور المالك تُخزَّن هنا نصاً خاماً (owner_password).
            "dna": scrub_credentials(state),
            "active_modules": active_modules,
            "terminology": terminology,
            "llm_analysis": "pending"
        }
    )

    db.session.add(tenant)
    db.session.commit()

    real_email = owner_email
    real_name = (state.get("owner_name") or "").strip()

    # 🌟 تطبيق الاستراتيجية غير التقليدية المميزة: دمج اسم الشركة ديناميكياً ليصبح "مالك (اسم الشركة)"
    if not real_name or "Owner" in real_name:
        real_name = f"مالك ({company_name})"

    # اسم مستخدم فريد من البريد — ومعالجة التصادم (a@x.com و a@y.com ينتجان نفس الاسم)
    base_username = owner_email.split("@")[0]
    username = base_username
    suffix = 1
    while User.query.filter_by(username=username).first() is not None:
        username = f"{base_username}{suffix}"
        suffix += 1

    owner_user = User(
        username=username,          # يوزرنيم فريد مستخرج من البريد
        name=real_name,             # تخزين الاسم بصيغة: مالك (اسم الشركة)
        email=real_email,
        tenant_id=tenant.id,
        is_active=True,
        # 🔒 مالك الشركة ليس مالك النظام! علم is_owner حصري لمالك
        # المنصة (tenant_id=NULL). المالك هنا يُعرَّف بدور Owner داخل شركته.
        is_owner=False
    )
    owner_user.set_password(owner_password)

    db.session.add(owner_user)
    db.session.commit()

    # ربطه بدور Owner
    from modules.system_owner.services.system_owner_service import create_roles_for_tenant
    roles = create_roles_for_tenant(tenant)
    owner_role = roles["owner"]

    db.session.add(UserRole(user_id=owner_user.id, role_id=owner_role.id))
    db.session.commit()

    return jsonify({"success": True, "tenant_id": tenant.id})
