from extensions import db
from flask import Blueprint, render_template, request, redirect, flash, url_for, jsonify, session
from flask_login import login_required, current_user

from modules.tenants.models.tenant_model import Tenant
from rbac.models.users import User
from rbac.models.roles import Role
from rbac.models.userroles import UserRole
from rbac.models.rolepermissions import RolePermission
from rbac.models.permissions import Permission


system_owner_bp = Blueprint(
    "system_owner",
    __name__,
    url_prefix="/system-owner",
    template_folder="../templates/system_owner",
    static_folder="../static/system_owner",
    static_url_path="/system-owner/static"
)


# ============================================================
#   SYSTEM OWNER CHECK
# ============================================================

def is_system_owner(user) -> bool:
    """
    هوية مالك النظام تُقرأ من علم is_owner في حساب المستخدم (المصدر الوحيد للحقيقة)
    — نفس العلم الذي يعتمده توجيه الدخول في auth_routes.py والـ middleware في app.py.
    لا يجوز اقساء بريد محدد هنا: أي مالك بعلم is_owner=True يدخل منطقته
    بأي بريد، وأي مستخدم عادي (حتى لو امتلك كل الصلاحيات) يُحجب.
    """
    if not user.is_authenticated:
        return False
    return bool(getattr(user, "is_owner", False))


def system_owner_required(view_func):
    from functools import wraps
    from flask import abort, redirect, url_for, session

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)

        if "impersonate_original_user_id" in session and not is_system_owner(current_user):
            return redirect(url_for("system_owner.exit_impersonation"))

        if not is_system_owner(current_user):
            abort(403)

        return view_func(*args, **kwargs)

    return wrapper


# ============================================================
#   OWNER ROLE ASSIGNMENT
# ============================================================

def ensure_owner_role(tenant_id: int):
    owner_role = Role.query.filter_by(name="Owner", tenant_id=tenant_id).first()
    if not owner_role:
        owner_role = Role(
            name="Owner",
            description="Company Owner",
            tenant_id=tenant_id,
        )
        db.session.add(owner_role)
        db.session.commit()

        for p in Permission.query.all():
            db.session.add(RolePermission(role_id=owner_role.id, permission_id=p.id))
        db.session.commit()

    return owner_role


def assign_owner_role(owner_user: User):
    owner_role = ensure_owner_role(owner_user.tenant_id)

    exists = UserRole.query.filter_by(
        user_id=owner_user.id,
        role_id=owner_role.id
    ).first()

    if not exists:
        db.session.add(UserRole(user_id=owner_user.id, role_id=owner_role.id))
        db.session.commit()


def get_company_owner_for_tenant(tenant_id: int) -> User | None:
    owner_role = Role.query.filter_by(name="Owner", tenant_id=tenant_id).first()
    if not owner_role:
        return None

    q = (
        User.query
        .join(UserRole, User.id == UserRole.user_id)
        .filter(
            UserRole.role_id == owner_role.id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True)
        )
    )

    return q.first()


# ============================================================
#   OWNER AUTO-PROVISION — ضمان وجود مالك لكل شركة
# ============================================================

def ensure_company_owner_user(tenant) -> User:
    """
    الإصلاح الجذري لخلل «لا يوجد Owner لهذه الشركة»:
    عند دخول مالك النظام إلى شركة بلا مالك، لا نفشل — بل نُنشئ المالك:
      1) إنشاء دور Owner بكامل الصلاحيات إن لم يكن موجوداً.
      2) ترقية أنسب مستخدم قائم (مدير عام → أول مستخدم نشط) إلى دور Owner.
      3) إن لم يكن في الشركة أي مستخدمين: إنشاء مستخدم مالك جديد.
    """
    import secrets

    # (1) ضمان وجود دور Owner بكامل الصلاحيات
    owner_role = ensure_owner_role(tenant.id)

    existing = get_company_owner_for_tenant(tenant.id)
    if existing:
        return existing

    # (2) ترقية أنسب مستخدم قائم داخل الشركة
    tenant_users = [
        u for u in User.query.filter_by(tenant_id=tenant.id).all()
        if u.is_active and not u.is_owner
    ]

    if tenant_users:
        # الأفضلية لصاحب دور إداري (مدير عام / General Manager)
        management_names = {"General Manager", "مدير عام", "Manager"}
        candidate = next(
            (u for u in tenant_users
             if any(r and (r.name in management_names) for r in u.roles)),
            None
        ) or tenant_users[0]

        existing_assignment = UserRole.query.filter_by(
            user_id=candidate.id, role_id=owner_role.id
        ).first()
        if not existing_assignment:
            db.session.add(UserRole(user_id=candidate.id, role_id=owner_role.id))
            db.session.commit()

        return candidate

    # (3) الشركة بلا مستخدمين: إنشاء مالك جديد
    owner_email = f"owner.{tenant.id}@company.local"
    owner_user = User(
        username=f"owner-{tenant.id}",
        name=f"مالك ({tenant.display_name})",
        email=owner_email,
        tenant_id=tenant.id,
        is_owner=False,
        is_active=True,
    )
    owner_user.set_password(secrets.token_urlsafe(24))

    db.session.add(owner_user)
    db.session.commit()

    db.session.add(UserRole(user_id=owner_user.id, role_id=owner_role.id))
    db.session.commit()

    return owner_user


# ============================================================
#   ROUTES
# ============================================================

@system_owner_bp.route("/dashboard")
@login_required
@system_owner_required
def dashboard():
    tenants = Tenant.query.all()
    users_count = User.query.count()

    return render_template(
        "system_owner/dashboard.html",
        tenants=tenants,
        users_count=users_count
    )


@system_owner_bp.route("/companies")
@login_required
@system_owner_required
def companies_list():
    tenants = Tenant.query.all()
    return render_template(
        "system_owner/companies.html",
        tenants=tenants
    )


@system_owner_bp.route("/companies/create")
@login_required
@system_owner_required
def create_company_form():
    return render_template("system_owner/create_company.html")


# ============================================================
#   ENTER COMPANY (IMPERSONATION AS OWNER)
# ============================================================

@system_owner_bp.route("/companies/<int:tenant_id>/enter")
@login_required
@system_owner_required
def enter_company(tenant_id):
    from flask_login import login_user
    from flask import session

    tenant = Tenant.query.get_or_404(tenant_id)

    # 🔧 الإصلاح الجذري: لم يعد الدخول يفشل لغياب مالك —
    # يُنشأ دور Owner وتُرتبط به أنسب مستخدم (أو يُنشأ مالك جديد) تلقائياً.
    owner = ensure_company_owner_user(tenant)

    if not owner:
        flash("تعذر تجهيز مالك لهذه الشركة — الرجاء المحاولة مجدداً أو إعادة بناء الصلاحيات (Reset RBAC).", "error")
        return redirect(url_for("system_owner.companies_list"))

    session["impersonate_original_user_id"] = current_user.id

    for key in list(session.keys()):
        if key not in ["impersonate_original_user_id"]:
            session.pop(key, None)

    session["current_tenant_id"] = tenant.id
    login_user(owner)

    ur = UserRole.query.filter_by(user_id=owner.id).first()
    if ur:
        session["impersonated_role_id"] = ur.role_id

    session.pop("permissions_cache", None)
    session.pop("role_cache", None)
    session.pop("active_role_id", None)

    return redirect("/dashboard")


# ============================================================
#   EXIT IMPERSONATION
# ============================================================

@system_owner_bp.route("/exit-impersonation")
@login_required
def exit_impersonation():
    from flask_login import login_user
    from flask import session, redirect

    original_id = session.get("impersonate_original_user_id")

    if not original_id:
        return redirect("/")

    original_user = User.query.get(original_id)

    if not original_user:
        return redirect("/")

    login_user(original_user)

    session.pop("impersonate_original_user_id", None)
    session.pop("current_tenant_id", None)
    session.pop("impersonated_role_id", None)
    session.pop("permissions_cache", None)
    session.pop("role_cache", None)
    session.pop("active_role_id", None)

    return redirect("/system-owner/companies")


# ============================================================
#   CREATE COMPANY (POST) — النسخة المحدثة للمراحل والأمان
# ============================================================

@system_owner_bp.route("/companies/create", methods=["POST"])
@login_required
@system_owner_required
def create_company_submit():
    form = {
        "legal_name": request.form.get("legal_name"),
        "display_name": request.form.get("display_name"),
        "entity_type": request.form.get("entity_type"),
        "country": request.form.get("country"),
        "currency": request.form.get("currency"),
        "tax_id": request.form.get("tax_id"),

        "business_description": request.form.get("business_description"),
        "business_path": request.form.get("business_path"),
        "business_model": request.form.get("business_model"),

        "has_inventory": request.form.get("has_inventory"),
        "has_services": request.form.get("has_services"),
        "needs_pos": request.form.get("needs_pos"),
        "needs_crm": request.form.get("needs_crm"),
        "needs_hr": request.form.get("needs_hr"),

        "owner_name": request.form.get("owner_name") or request.form.get("display_name") + " Owner",
        "owner_email": request.form.get("owner_email"),
        "owner_password": request.form.get("owner_password"),
    }

    if not form["legal_name"] or not form["display_name"]:
        flash("الرجاء تعبئة الاسم القانوني والاسم التجاري.", "error")
        return redirect(url_for("system_owner.create_company_form"))

    if not form["owner_email"] or not form["owner_password"]:
        flash("يجب إدخال بريد وكلمة سر للمالك.", "error")
        return redirect(url_for("system_owner.create_company_form"))

    from modules.system_owner.services.system_owner_service import create_company
    tenant = create_company(form)

    flash("تم إنشاء الشركة وربط المالك بدور Owner بنجاح", "success")
    return redirect(url_for("system_owner.companies_list"))


# ============================================================
#   RE‑ANALYZE COMPANY (POST)
# ============================================================

@system_owner_bp.route("/companies/<int:tenant_id>/reanalyze", methods=["POST"])
@login_required
@system_owner_required
def reanalyze_company(tenant_id):
    tenant = Tenant.query.get_or_404(tenant_id)

    from modules.system_owner.services.system_owner_service import analyze_company_with_llm
    new_analysis = analyze_company_with_llm(tenant)

    tenant.update_settings(llm_analysis=new_analysis)
    db.session.commit()

    return {"analysis": new_analysis}


# ============================================================
#   FULL TENANT CLEANUP
# ============================================================

from sqlalchemy import text

def full_cleanup_for_tenant(tenant_id):
    from extensions import db

    # Inventory
    from modules.inventory.models.inventory_model import InventoryItem
    from modules.inventory.models.stock_movement_model import StockMovement
    from modules.inventory.models.stock_transfer_model import StockTransfer

    # Items
    from modules.items.models.items_model import Item, ItemUnit

    # Sales
    from modules.sales_orders.models.sales_orders_model import SalesOrder, SalesOrderItem
    from modules.sales_orders.models.sales_order_timeline import SalesOrderTimeline

    # Shipments
    from modules.shipments.models.shipments_model import ShipmentHeader, ShipmentLine

    # Purchase
    from modules.purchase_orders.models.purchase_order_model import (
        PurchaseOrder,
        PurchaseOrderItem,
        PurchaseOrderFile,
        PurchaseOrderTimeline
    )

    # Receiving
    from modules.receiving.models.receiving_header import ReceivingHeader
    from modules.receiving.models.receiving_line import ReceivingLine

    # Customers / Suppliers
    from modules.customers.models.customers_model import Customer
    from modules.suppliers.models.suppliers_model import Supplier

    # Warehouses
    from modules.warehouses.models.warehouses_model import Warehouse

    # RBAC
    from rbac.models.userroles import UserRole
    from rbac.models.roles import Role
    from rbac.models.rolepermissions import RolePermission
    from rbac.models.users import User

    # Tenant
    from modules.tenants.models.tenant_model import Tenant
    from modules.api_access.models.api_key_model import (
        ApiKey,
        ApiMonthlyUsage,
        ApiRateLimitWindow,
    )

    try:
        sqlite_backend = db.engine.dialect.name == "sqlite"
        if sqlite_backend:
            db.session.execute(text("PRAGMA foreign_keys = OFF;"))

        sales_ids = [s.id for s in SalesOrder.query.filter_by(tenant_id=tenant_id).all()]
        po_ids    = [p.id for p in PurchaseOrder.query.filter_by(tenant_id=tenant_id).all()]
        item_ids  = [i.id for i in Item.query.filter_by(tenant_id=tenant_id).all()]

        user_ids  = [u.id for u in User.query.filter_by(tenant_id=tenant_id).all()]
        role_ids  = [r.id for r in Role.query.filter_by(tenant_id=tenant_id).all()]

        if po_ids:
            receiving_header_ids = [
                r.id for r in ReceivingHeader.query.filter(ReceivingHeader.po_id.in_(po_ids)).all()
            ]

            if receiving_header_ids:
                ReceivingLine.query.filter(ReceivingLine.header_id.in_(receiving_header_ids)).delete(synchronize_session=False)
                ReceivingHeader.query.filter(ReceivingHeader.id.in_(receiving_header_ids)).delete(synchronize_session=False)

        if sales_ids:
            SalesOrderItem.query.filter(SalesOrderItem.sales_order_id.in_(sales_ids)).delete(synchronize_session=False)
            SalesOrderTimeline.query.filter(SalesOrderTimeline.sales_order_id.in_(sales_ids)).delete(synchronize_session=False)
            SalesOrder.query.filter(SalesOrder.id.in_(sales_ids)).delete(synchronize_session=False)

        tenant_shipment_ids = db.session.query(ShipmentHeader.id).filter_by(
            tenant_id=tenant_id
        )
        ShipmentLine.query.filter(
            ShipmentLine.header_id.in_(tenant_shipment_ids)
        ).delete(synchronize_session=False)
        ShipmentHeader.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        if po_ids:
            PurchaseOrderItem.query.filter(PurchaseOrderItem.purchase_order_id.in_(po_ids)).delete(synchronize_session=False)
            PurchaseOrderFile.query.filter(PurchaseOrderFile.purchase_order_id.in_(po_ids)).delete(synchronize_session=False)
            PurchaseOrderTimeline.query.filter(PurchaseOrderTimeline.purchase_order_id.in_(po_ids)).delete(synchronize_session=False)
            PurchaseOrder.query.filter(PurchaseOrder.id.in_(po_ids)).delete(synchronize_session=False)

        StockMovement.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        StockTransfer.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        InventoryItem.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        ItemUnit.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        Item.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        Warehouse.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        Customer.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        Supplier.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        tenant_api_key_ids = db.session.query(ApiKey.id).filter_by(tenant_id=tenant_id)
        ApiRateLimitWindow.query.filter(
            ApiRateLimitWindow.api_key_id.in_(tenant_api_key_ids)
        ).delete(synchronize_session=False)
        ApiMonthlyUsage.query.filter_by(tenant_id=tenant_id).delete(
            synchronize_session=False
        )
        ApiKey.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        if user_ids:
            UserRole.query.filter(UserRole.user_id.in_(user_ids)).delete(synchronize_session=False)

        if role_ids:
            RolePermission.query.filter(RolePermission.role_id.in_(role_ids)).delete(synchronize_session=False)

        Role.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        User.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        Tenant.query.filter_by(id=tenant_id).delete()

        if sqlite_backend:
            db.session.execute(text("PRAGMA foreign_keys = ON;"))
        db.session.commit()

    except Exception as e:
        db.session.rollback()
        if db.engine.dialect.name == "sqlite":
            db.session.execute(text("PRAGMA foreign_keys = ON;"))
        raise


# ============================================================
#   DELETE COMPANY
# ============================================================

@system_owner_bp.route("/companies/<int:tenant_id>/delete", methods=["POST"])
@login_required
@system_owner_required
def delete_company(tenant_id):
    tenant = Tenant.query.get_or_404(tenant_id)
    full_cleanup_for_tenant(tenant_id)

    users = User.query.filter_by(tenant_id=tenant_id).all()
    user_ids = [u.id for u in users]

    if user_ids:
        UserRole.query.filter(UserRole.user_id.in_(user_ids)).delete(synchronize_session=False)

    User.query.filter_by(tenant_id=tenant_id).delete()
    Role.query.filter_by(tenant_id=tenant_id).delete()

    db.session.delete(tenant)
    db.session.commit()

    flash("تم حذف الشركة بالكامل", "success")
    return redirect(url_for("system_owner.companies_list"))


# ============================================================
#   ENTER COMPANY AS USER
# ============================================================

@system_owner_bp.route("/companies/<int:tenant_id>/enter-as/<int:user_id>")
@login_required
@system_owner_required
def enter_company_as_user(tenant_id, user_id):
    from flask_login import login_user
    from flask import session

    Tenant.query.get_or_404(tenant_id)
    user = User.query.filter_by(id=user_id, tenant_id=tenant_id).first()

    if not user:
        flash("المستخدم غير موجود داخل هذه الشركة", "error")
        return redirect(url_for("system_owner.companies_list"))

    session["impersonate_original_user_id"] = current_user.id

    for key in list(session.keys()):
        if key not in ["impersonate_original_user_id"]:
            session.pop(key, None)

    session["current_tenant_id"] = tenant_id
    login_user(user)

    ur = UserRole.query.filter_by(user_id=user.id).first()
    if ur:
        session["impersonated_role_id"] = ur.role_id

    session.pop("permissions_cache", None)
    session.pop("role_cache", None)
    session.pop("active_role_id", None)

    if user.has_role("Owner") or user.has_role("General Manager"):
        return redirect("/dashboard")
    if user.has_role("Sales Manager") or user.has_role("Sales Officer"):
        return redirect("/sales-orders")
    if user.has_role("Procurement Manager") or user.has_role("Procurement Officer"):
        return redirect("/purchase-orders")
    if user.has_role("Warehouse Manager") or user.has_role("Warehouse Keeper"):
        return redirect("/inventory-hub")
    if user.has_role("Accountant"):
        return redirect("/expenses")
    if user.has_role("HR"):
        return redirect("/users")

    return redirect("/welcome/")


# ============================================================
#   COMPANY USERS JSON
# ============================================================

@system_owner_bp.route("/companies/<int:tenant_id>/users-json")
@login_required
@system_owner_required
def company_users_json(tenant_id):
    Tenant.query.get_or_404(tenant_id)
    users = User.query.filter_by(tenant_id=tenant_id).all()

    data = []
    for u in users:
        ur = UserRole.query.filter_by(user_id=u.id).first()
        role_name = None
        if ur:
            r = Role.query.get(ur.role_id)
            role_name = r.name if r else None

        data.append({
            "id": u.id,
            "name": u.name,
            "role_name": role_name or "بدون دور"
        })

    return jsonify({"users": data})


@system_owner_bp.route("/companies/<int:tenant_id>/reset-rbac", methods=["POST"])
@login_required
@system_owner_required
def reset_rbac_for_company(tenant_id):
    tenant = Tenant.query.get_or_404(tenant_id)

    from modules.system_owner.services.system_owner_service import create_roles_for_tenant
    create_roles_for_tenant(tenant)

    flash("تم إعادة بناء الأدوار والصلاحيات لهذه الشركة بنجاح", "success")
    return redirect(url_for("system_owner.companies_list"))
    

# ============================================================
#   COMPANY BUILDER — API (تثبيت وحفظ بيانات المالك خطوة بخطوة)
# ============================================================

# مخزن خادمي مؤقت (بصلاحية 15 دقيقة) لعدم حفظ كلمة مرور العميل أبداً داخل كوكي الجلسة
import time as _time
import secrets as _secrets
_TEMP_BUILDER_SECRETS = {}
_TEMP_BUILDER_TTL = 900  # 15 minutes


def _prune_builder_secrets():
    now = _time.time()
    expired = [k for k, v in _TEMP_BUILDER_SECRETS.items() if now - v.get("_ts", 0) > _TEMP_BUILDER_TTL]
    for k in expired:
        _TEMP_BUILDER_SECRETS.pop(k, None)


@system_owner_bp.route("/api/company_builder/step", methods=["POST"])
@login_required
@system_owner_required
def api_company_builder_step():
    payload = request.get_json() or {}
    _prune_builder_secrets()

    if any(k in payload for k in ("owner_email", "owner_password", "owner_name")):
        bid = session.get("temp_builder_id") or _secrets.token_urlsafe(24)
        session["temp_builder_id"] = bid
        entry = _TEMP_BUILDER_SECRETS.setdefault(bid, {"_ts": _time.time()})
        entry["_ts"] = _time.time()
        if "owner_email" in payload:
            entry["owner_email"] = payload.get("owner_email")
        if "owner_password" in payload:
            entry["owner_password"] = payload.get("owner_password")
        if "owner_name" in payload:
            entry["owner_name"] = payload.get("owner_name")

    from modules.system_owner.services.system_owner_service import company_builder_step
    return company_builder_step(payload)


@system_owner_bp.route("/api/company_builder/finalize", methods=["POST"])
@login_required
@system_owner_required
def api_company_builder_finalize():
    state = request.get_json() or {}
    _prune_builder_secrets()

    bid = session.pop("temp_builder_id", None)
    entry = _TEMP_BUILDER_SECRETS.pop(bid, {}) if bid else {}

    if not state.get("owner_email"):
        state["owner_email"] = entry.get("owner_email")
    if not state.get("owner_password"):
        state["owner_password"] = entry.get("owner_password")
    if not state.get("owner_name"):
        state["owner_name"] = entry.get("owner_name") or "Company Owner"

    from modules.system_owner.services.system_owner_service import company_builder_finalize
    return company_builder_finalize(state)
