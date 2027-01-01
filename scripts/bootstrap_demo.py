# -*- coding: utf-8 -*-
"""
تهيئة أولية تجريبية (Demo Bootstrap)
لا تُنفَّذ عند الإقلاع إلا مع ضبط DEMO_BOOTSTRAP=1 صراحةً —
تجهّز النظام كاملاً ببيانات عرض قابلة للاستكشاف:

  - صلاحيات النظام الكاملة (من PERMISSION_MAP)
  - حساب مالك نظام تجريبي
  - شركة تجريبية + مدير
  - مستودع + أصناف + عميل + مورد + رصيد افتتاحي

البيانات تُنشأ مرة واحدة فقط (idempotent).
للتخصيص عبر متغيرات البيئة: DEMO_OWNER_EMAIL / DEMO_ADMIN_EMAIL / DEMO_PASSWORD.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

# ملاحظة: لا نستورد create_app هنا على مستوى الوحدة — app.py يستورد
# bootstrap_if_empty أثناء إقلاعه، وأي استيراد متبادل على هذا المستوى
# يسبب circular import (تنفيذ app.py مرتين). الاستيراد يجري داخل __main__ فقط.

from extensions import db

from rbac.models.permissions import Permission
from rbac.models.users import User
from rbac.utils.permission_map import PERMISSION_MAP

DEMO_OWNER_EMAIL = os.getenv("DEMO_OWNER_EMAIL", "owner@demo.local")
DEMO_ADMIN_EMAIL = os.getenv("DEMO_ADMIN_EMAIL", "admin@demo.local")
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "")


def demo_bootstrap_enabled():
    """Demo accounts are created on startup only with an explicit opt-in."""
    return os.getenv("DEMO_BOOTSTRAP", "").strip().lower() in {"1", "true", "yes", "on"}


def _seed_permissions():
    """مزامنة الصلاحيات القياسية"""
    created = 0
    for code, meta in PERMISSION_MAP.items():
        if not Permission.query.filter_by(code=code).first():
            arabic = getattr(meta, "arabic_name", None)
            db.session.add(Permission(
                code=code,
                name=code.replace("_", " ").title(),
                description=f"Permission: {code}",
                arabic_name=arabic,
            ))
            created += 1
    db.session.commit()
    print(f"  ✔ الصلاحيات: {created} جديدة")


def _make_owner():
    if not User.query.filter_by(email=DEMO_OWNER_EMAIL).first():
        u = User(username="owner", email=DEMO_OWNER_EMAIL,
                 is_active=True, is_owner=True, tenant_id=None)
        u.set_password(DEMO_PASSWORD)
        db.session.add(u)
        print(f"  ✔ مالك النظام: {DEMO_OWNER_EMAIL}")


def _make_tenant_world():
    from modules.tenants.models.tenant_model import Tenant
    from modules.warehouses.models.warehouses_model import Warehouse
    from modules.items.models.items_model import Item
    from modules.customers.models.customers_model import Customer
    from modules.suppliers.models.suppliers_model import Supplier
    from rbac.models.roles import Role
    from rbac.models.rolepermissions import RolePermission
    from rbac.models.userroles import UserRole

    tenant = Tenant(
        legal_name="شركة الأفق للتجارة (تجريبي)",
        display_name="شركة الأفق",
        entity_type="company",
        country="SY",
        currency="SYP",
        business_model="تجارة عامة",
    )
    db.session.add(tenant)
    db.session.flush()

    admin = User(username="admin", name="مدير الشركة",
                 email=DEMO_ADMIN_EMAIL, is_active=True,
                 tenant_id=tenant.id)
    admin.set_password(DEMO_PASSWORD)
    db.session.add(admin)
    db.session.flush()

    # دور Owner بكل الصلاحيات — يطابق هيكل الشركات الحقيقية
    # (حتى يعمل «دخول كـ Owner» من منطقة مالك النظام على بيانات العرض)
    admin_role = Role(name="Owner", description="مالك الشركة (عرض تجريبي، كل الصلاحيات)",
                      tenant_id=tenant.id)
    db.session.add(admin_role)
    db.session.flush()
    for perm in Permission.query.all():
        db.session.add(RolePermission(role_id=admin_role.id, permission_id=perm.id))
    db.session.add(UserRole(user_id=admin.id, role_id=admin_role.id))

    wh = Warehouse(name="المستودع الرئيسي", tenant_id=tenant.id)
    db.session.add(wh)
    db.session.flush()

    items = [
        ("لابتوب Dell Latitude 5540", "EL-001", 4_500_000, 5_200_000),
        ("طابعة HP LaserJet Pro", "EL-002", 1_200_000, 1_550_000),
        ("ماوس لاسلكي Logitech", "EL-003", 85_000, 120_000),
        ("شاشة Samsung 24 بوصة", "EL-004", 1_800_000, 2_200_000),
    ]
    for name, code, cost, price in items:
        db.session.add(Item(name=name, normalized_name=name, code=code,
                            tenant_id=tenant.id, cost_price=cost, base_price=price))

    db.session.add(Customer(name="مؤسسة النور", phone="0991111111",
                            tenant_id=tenant.id))
    db.session.add(Customer(name="شركة البركة", phone="0992222222",
                            tenant_id=tenant.id))

    try:
        db.session.add(Supplier(name="مورد التقنية الحديثة", phone="0933333333",
                                tenant_id=tenant.id))
    except Exception:
        pass

    db.session.commit()

    # رصيد افتتاحي عبر محرك المخزون (دفتر حركات سليم)
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator
    item_rows = Item.query.filter_by(tenant_id=tenant.id).all()
    opening = {"EL-001": 15, "EL-002": 10, "EL-003": 60, "EL-004": 12}
    for it in item_rows:
        qty = opening.get(it.code)
        if qty:
            OperationsCoordinator.execute("receiving", {
                "item_id": it.id, "warehouse_id": wh.id,
                "qty": qty, "tenant_id": tenant.id,
                "note": "رصيد افتتاحي تجريبي",
            })
    db.session.commit()
    print(f"  ✔ شركة تجريبية + {len(item_rows)} أصناف برصيد افتتاحي")
    print(f"  ✔ مدير الشركة: {DEMO_ADMIN_EMAIL}")

    # المحاسبة + الموارد البشرية (بيانات عرض قابلة للاستكشاف)
    try:
        _seed_accounting_and_hr(tenant)
    except Exception as e:
        db.session.rollback()
        print(f"  ⚠ تخطي تهيئة المحاسبة والموارد البشرية: {e}")


def _seed_accounting_and_hr(tenant):
    """دليل حسابات + أقسام + موظفون + قيد افتتاحي + مسير رواتب تجريبي"""
    from modules.accounting.services.accounting_service import (
        ensure_default_accounts, create_journal_entry,
    )

    ensure_default_accounts(tenant.id)

    # قيد افتتاحي: مخزون + نقدية في الصندوق مقابل رأس المال
    from modules.accounting.models.accounting_models import Account
    cash = Account.query.filter_by(tenant_id=tenant.id, code="1101").first()
    inventory = Account.query.filter_by(tenant_id=tenant.id, code="1104").first()
    capital = Account.query.filter_by(tenant_id=tenant.id, code="3101").first()

    # قيمة المخزون الافتتاحي (15×4.5M + 10×1.2M + 60×85K + 12×1.8M)
    opening_inventory_value = 106_200_000
    opening_cash = 10_000_000

    create_journal_entry(
        data={
            "tenant_id": tenant.id,
            "entry_date": None,
            "description": "قيد افتتاحي — تأسيس الشركة (مخزون ونقدية مقابل رأس المال)",
        },
        lines=[
            {"account_id": inventory.id, "debit": opening_inventory_value, "credit": 0,
             "description": "مخزون افتتاحي"},
            {"account_id": cash.id, "debit": opening_cash, "credit": 0,
             "description": "نقدية افتتاحية في الصندوق"},
            {"account_id": capital.id, "debit": 0,
             "credit": opening_inventory_value + opening_cash,
             "description": "رأس المال المدفوع"},
        ],
        auto_post=True,
        source="manual",
    )

    # ---- الموارد البشرية: أقسام + موظفون ----
    from modules.hr.models.hr_models import Department, Employee
    from datetime import date

    departments = [
        ("الإدارة العامة", "ADM"),
        ("المبيعات", "SALES"),
        ("المشتريات والمستودعات", "PROC"),
        ("المحاسبة والمالية", "FIN"),
        ("الموارد البشرية", "HR"),
    ]
    dept_map = {}
    for name, code in departments:
        dept = Department(tenant_id=tenant.id, name=name, code=code)
        db.session.add(dept)
        db.session.flush()
        dept_map[code] = dept

    employees = [
        ("سامر الحلبي", "ADM", "مدير عام", 4_000_000),
        ("ليلى العلي", "SALES", "مديرة مبيعات", 2_800_000),
        ("خالد الشامي", "SALES", "موظف مبيعات", 1_500_000),
        ("منى الديري", "PROC", "مسؤولة مشتريات", 2_000_000),
        ("يوسف القصيري", "PROC", "أمين مستودع", 1_200_000),
        ("رنا الأسدي", "FIN", "محاسبة أولى", 2_200_000),
        ("عمر الطرابلسي", "HR", "مسؤول موارد بشرية", 1_800_000),
    ]
    for idx, (name, dept_code, position, salary) in enumerate(employees, start=1):
        db.session.add(Employee(
            tenant_id=tenant.id,
            employee_code=f"EMP-{idx:04d}",
            full_name=name,
            department_id=dept_map[dept_code].id,
            position=position,
            base_salary=salary,
            hire_date=date(2024, 1, 1),
            status="active",
        ))

    db.session.commit()
    print(f"  ✔ دليل حسابات + قيد افتتاحي + {len(departments)} أقسام + {len(employees)} موظفين")


def bootstrap_if_empty():
    """تنفيذ التهيئة فقط إذا لم يوجد أي مستخدم (قاعدة جديدة)"""
    if User.query.count() > 0:
        return False
    if len(DEMO_PASSWORD) < 12:
        raise ValueError("DEMO_PASSWORD must be set to at least 12 characters for demo bootstrap")

    print("🚀 تهيئة أولية لقاعدة بيانات فارغة (وضع العرض التجريبي)...")
    _seed_permissions()
    _make_owner()
    _make_tenant_world()
    db.session.commit()
    print(f"""
✅ التهيئة اكتملت — أُنشئت حسابات العرض للبريدين:
   مالك النظام : {DEMO_OWNER_EMAIL}
   مدير الشركة : {DEMO_ADMIN_EMAIL}
   لم تُطبع كلمات المرور في السجل.
""")
    return True


if __name__ == "__main__":
    from app import create_app
    app = create_app()
    with app.app_context():
        bootstrap_if_empty()
