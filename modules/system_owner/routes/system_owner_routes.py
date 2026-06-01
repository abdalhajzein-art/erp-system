from extensions import db
from flask import Blueprint, render_template, request, redirect, flash, url_for, jsonify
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
    if not user.is_authenticated:
        return False
    return user.email == "abd.alhajzein@gmail.com"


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
            User.tenant_id == tenant_id
        )
    )

    return q.first()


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
    owner = get_company_owner_for_tenant(tenant.id)

    if not owner:
        flash("لا يوجد Owner لهذه الشركة", "error")
        return redirect(url_for("system_owner.companies_list"))

    # حفظ المستخدم الأصلي
    session["impersonate_original_user_id"] = current_user.id

    # تنظيف كامل للسيشن
    for key in list(session.keys()):
        if key not in ["impersonate_original_user_id"]:
            session.pop(key, None)

    # تحديد التينانت الجديد
    session["current_tenant_id"] = tenant.id

    # تسجيل الدخول كمستخدم الشركة الحقيقي
    login_user(owner)

    # تحديد الدور impersonated
    ur = UserRole.query.filter_by(user_id=owner.id).first()
    if ur:
        session["impersonated_role_id"] = ur.role_id

    # تنظيف أي كاش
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

    # تنظيف كامل
    session.pop("impersonate_original_user_id", None)
    session.pop("current_tenant_id", None)
    session.pop("impersonated_role_id", None)
    session.pop("permissions_cache", None)
    session.pop("role_cache", None)
    session.pop("active_role_id", None)

    return redirect("/system-owner/companies")


# ============================================================
#   CREATE COMPANY (POST) — النسخة الجديدة (DNA حر)
# ============================================================

@system_owner_bp.route("/companies/create", methods=["POST"])
@login_required
@system_owner_required
def create_company_submit():

    # -----------------------------------
    # 1) قراءة الحقول الجديدة من الفورم
    # -----------------------------------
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

        "owner_email": request.form.get("owner_email"),
        "owner_password": request.form.get("owner_password"),
    }

    # -----------------------------------
    # 2) التحقق الأساسي
    # -----------------------------------
    if not form["legal_name"] or not form["display_name"]:
        flash("الرجاء تعبئة الاسم القانوني والاسم التجاري.", "error")
        return redirect(url_for("system_owner.create_company_form"))

    if not form["owner_email"] or not form["owner_password"]:
        flash("يجب إدخال بريد وكلمة سر للمالك.", "error")
        return redirect(url_for("system_owner.create_company_form"))

    # -----------------------------------
    # 3) استدعاء create_company الحقيقي
    # -----------------------------------
    from modules.system_owner.services.system_owner_service import create_company
    tenant = create_company(form)

    flash("تم إنشاء الشركة وربط المالك بدور Owner", "success")
    return redirect(url_for("system_owner.companies_list"))

# ============================================================
#   RE‑ANALYZE COMPANY (POST)
# ============================================================

@system_owner_bp.route("/companies/<int:tenant_id>/reanalyze", methods=["POST"])
@login_required
@system_owner_required
def reanalyze_company(tenant_id):

    tenant = Tenant.query.get_or_404(tenant_id)

    # استدعاء دالة التحليل من السيرفس
    from modules.system_owner.services.system_owner_service import analyze_company_with_llm

    new_analysis = analyze_company_with_llm(tenant)

    # تخزين التحليل الجديد داخل settings_json
    tenant.update_settings(llm_analysis=new_analysis)
    db.session.commit()

    return {"analysis": new_analysis}

# ============================================================
#   FULL TENANT CLEANUP
# ============================================================

from sqlalchemy import text

def full_cleanup_for_tenant(tenant_id):
    from extensions import db

    # ============================
    # استيراد الموديلات
    # ============================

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

    try:
        print("\n🚨 تعطيل قيود الـ FK مؤقتًا (SQLite Safe Mode)\n")
        db.session.execute(text("PRAGMA foreign_keys = OFF;"))

        print("\n🚀 بدء الحذف الكامل\n")

        # ============================================================
        # 1) جلب IDs الأساسية
        # ============================================================

        sales_ids = [s.id for s in SalesOrder.query.filter_by(tenant_id=tenant_id).all()]
        po_ids    = [p.id for p in PurchaseOrder.query.filter_by(tenant_id=tenant_id).all()]
        item_ids  = [i.id for i in Item.query.filter_by(tenant_id=tenant_id).all()]

        user_ids  = [u.id for u in User.query.filter_by(tenant_id=tenant_id).all()]
        role_ids  = [r.id for r in Role.query.filter_by(tenant_id=tenant_id).all()]

        # ============================================================
        # 2) Receiving
        # ============================================================

        if po_ids:
            receiving_header_ids = [
                r.id for r in ReceivingHeader.query.filter(ReceivingHeader.po_id.in_(po_ids)).all()
            ]

            if receiving_header_ids:
                ReceivingLine.query.filter(
                    ReceivingLine.header_id.in_(receiving_header_ids)
                ).delete(synchronize_session=False)

                ReceivingHeader.query.filter(
                    ReceivingHeader.id.in_(receiving_header_ids)
                ).delete(synchronize_session=False)

        # ============================================================
        # 3) Sales
        # ============================================================

        if sales_ids:
            SalesOrderItem.query.filter(
                SalesOrderItem.sales_order_id.in_(sales_ids)
            ).delete(synchronize_session=False)

            SalesOrderTimeline.query.filter(
                SalesOrderTimeline.sales_order_id.in_(sales_ids)
            ).delete(synchronize_session=False)

            SalesOrder.query.filter(
                SalesOrder.id.in_(sales_ids)
            ).delete(synchronize_session=False)

        # ============================================================
        # 4) Shipments
        # ============================================================

        ShipmentLine.query.delete(synchronize_session=False)
        ShipmentHeader.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        # ============================================================
        # 5) Purchase Orders
        # ============================================================

        if po_ids:
            PurchaseOrderItem.query.filter(
                PurchaseOrderItem.purchase_order_id.in_(po_ids)
            ).delete(synchronize_session=False)

            PurchaseOrderFile.query.filter(
                PurchaseOrderFile.purchase_order_id.in_(po_ids)
            ).delete(synchronize_session=False)

            PurchaseOrderTimeline.query.filter(
                PurchaseOrderTimeline.purchase_order_id.in_(po_ids)
            ).delete(synchronize_session=False)

            PurchaseOrder.query.filter(
                PurchaseOrder.id.in_(po_ids)
            ).delete(synchronize_session=False)

        # ============================================================
        # 6) Inventory
        # ============================================================

        StockMovement.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        StockTransfer.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        InventoryItem.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        # ============================================================
        # 7) Items
        # ============================================================

        ItemUnit.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        Item.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        # ============================================================
        # 8) Warehouses / Customers / Suppliers
        # ============================================================

        Warehouse.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        Customer.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)
        Supplier.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        # ============================================================
        # 9) RBAC (الحذف الصحيح)
        # ============================================================

        # user_roles → عبر user_id
        if user_ids:
            UserRole.query.filter(UserRole.user_id.in_(user_ids)).delete(synchronize_session=False)

        # role_permissions → عبر role_id
        if role_ids:
            RolePermission.query.filter(RolePermission.role_id.in_(role_ids)).delete(synchronize_session=False)

        # roles
        Role.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        # users
        User.query.filter_by(tenant_id=tenant_id).delete(synchronize_session=False)

        # ============================================================
        # 10) Tenant
        # ============================================================

        Tenant.query.filter_by(id=tenant_id).delete()

        print("\n🔄 إعادة تفعيل قيود الـ FK\n")
        db.session.execute(text("PRAGMA foreign_keys = ON;"))

        db.session.commit()
        print("\n✅ تم الحذف الكامل بنجاح — بدون أي FK errors\n")

    except Exception as e:
        print("\n❌ خطأ — Rollback\n")
        print(e)
        db.session.rollback()
        db.session.execute(text("PRAGMA foreign_keys = ON;"))
        raise


# ============================================================
#   DELETE COMPANY
# ============================================================

@system_owner_bp.route("/companies/<int:tenant_id>/delete", methods=["POST", "GET"])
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

    return redirect("/welcome")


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