# -*- coding: utf-8 -*-
"""المرحلة 6 — حسابات العرض التفاعلي (Demo Sandbox).

لكل زائر شركة عرض **خاصة به** ومؤقتة: تُنشأ عند الطلب بالقطاع الذي يختاره (مطعم،
صيدلية، تجارة وتجزئة) ببيانات واقعية، ويُسجَّل دخوله تلقائيًا بمالكها. تنتهي بعد
مدة محددة وتُمحى بياناتها وحدائقها مع إعادة تدوير الحسابات المنتهية، ولا يرى
الزائر إلا بيانات شركته (قواعد العزل نفسها). الجلسة تحمل علامة `demo_sandbox`
يقرؤها حارس مسارات يمنع ما لا معنى له في عرض (الفوترة، مفاتيح API، مالك النظام…).
"""
import secrets
from datetime import datetime, timedelta

from flask import current_app, g

from extensions import db
from modules.demo_sandbox.seed_data import DEFAULT_SECTOR, PURCHASE_ORDERS, SALES_ORDERS, SECTORS

SANDBOX_KEY = "sandbox"            # داخل tenant.settings_json
SESSION_KEY = "demo_sandbox"       # داخل جلسة Flask
# جداول تُحفظ عند إعادة الضبط (حتى يبقى الدخول ممكنًا) — تُمسح فقط عند انتهاء الحساب
KEEP_TABLES = {"tenants", "users", "roles", "role_permissions", "user_roles", "sessions", "permissions"}
DEFAULT_TTL_HOURS = 6
DEFAULT_MAX_LIVE = 25


# ============================================================
#   إعدادات
# ============================================================

def _setting(key, default):
    """قيمة من إعداد التطبيق أو متغير البيئة بالاسم نفسه (المتغير أولًا) ثم الافتراضي."""
    from os import getenv

    env_value = getenv(key)
    if env_value not in (None, ""):
        return env_value
    return current_app.config.get(key, default)


def _flag(key, default=True) -> bool:
    value = _setting(key, default)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def sandbox_enabled() -> bool:
    return _flag("DEMO_SANDBOX_ENABLED", True)


def ttl_hours() -> int:
    try:
        return max(1, int(_setting("DEMO_SANDBOX_TTL_HOURS", DEFAULT_TTL_HOURS)))
    except (TypeError, ValueError):
        return DEFAULT_TTL_HOURS


def max_live() -> int:
    try:
        return max(1, int(_setting("DEMO_SANDBOX_MAX_LIVE", DEFAULT_MAX_LIVE)))
    except (TypeError, ValueError):
        return DEFAULT_MAX_LIVE


def sector_choices():
    """بطاقات القطاعات لصفحة الدخول (بدون بيانات البذر)."""
    return [{"code": code, "name_ar": d["name_ar"], "title": d["title"], "description": d["description"],
             "icon": d["icon"], "accent": d["accent"]} for code, d in SECTORS.items()]


# ============================================================
#   تعريف الحساب التجريبي
# ============================================================

def sandbox_meta(tenant):
    settings = getattr(tenant, "settings_json", None) or {}
    meta = settings.get(SANDBOX_KEY)
    return meta if isinstance(meta, dict) else None


def is_sandbox_tenant(tenant) -> bool:
    return sandbox_meta(tenant) is not None


def session_sandbox():
    """قاموس جلسة العرض إن كانت الجلسة الحالية جلسة عرض سارية، وإلا None."""
    from flask import session

    meta = session.get(SESSION_KEY)
    if not isinstance(meta, dict):
        return None
    if g.get("is_system_owner", False):
        return None
    if g.get("current_tenant_id", None) != meta.get("tenant_id"):
        return None
    expires = meta.get("expires_at")
    if expires and datetime.utcnow() >= datetime.fromisoformat(expires):
        return None
    return meta


def mark_session(tenant):
    from flask import session

    meta = sandbox_meta(tenant) or {}
    session[SESSION_KEY] = {"tenant_id": tenant.id, "sector": meta.get("sector"),
                            "expires_at": meta.get("expires_at")}
    session.modified = True


# ============================================================
#   مسح بيانات شركة (عام — يعتمد على مخطط قاعدة البيانات)
# ============================================================

def _fk_parent_tables(table, tenant_tables):
    """جداول والدية (لها tenant_id) يشير إليها الجدول بمفتاح أجنبي."""
    parents = []
    for fk in table.foreign_keys:
        target = fk.column.table
        if target.name in tenant_tables and target.name not in KEEP_TABLES:
            parents.append((fk.parent.name, target))
    return parents


def wipe_tenant_data(tenant_id: int):
    """يمحو كل صف يخص الشركة من كل الجداول: بالعمود tenant_id مباشرة، أو بمفتاح
    أجنبي إلى جدول يخصها (سطور الأوامر بلا tenant_id مثلًا). الأبناء قبل الآباء
    (ترتيب المخطط المعكوس) لتفادي قيود المفاتيح على PostgreSQL. يُنفَّذ بـ SQL خام
    ليكون خارج حارس العمليات الجماعية بمستأجر الجلسة."""
    from sqlalchemy import bindparam, text

    metadata = db.metadata
    tenant_tables = {t.name for t in metadata.sorted_tables if "tenant_id" in t.c}
    deleted = 0
    for table in reversed(metadata.sorted_tables):
        if table.name in KEEP_TABLES:
            continue
        if "tenant_id" in table.c:
            result = db.session.execute(text(f"DELETE FROM {table.name} WHERE tenant_id = :tid"), {"tid": tenant_id})
            deleted += result.rowcount or 0
            continue
        for col, parent in _fk_parent_tables(table, tenant_tables):
            sql = (f"DELETE FROM {table.name} WHERE {col} IN "
                   f"(SELECT id FROM {parent.name} WHERE {parent.name}.tenant_id = :tid)")
            result = db.session.execute(text(sql), {"tid": tenant_id})
            deleted += result.rowcount or 0
    db.session.flush()
    return deleted


# ============================================================
#   البذر
# ============================================================

def _seed(tenant, user, data):
    """أصناف وعملاء وموردون ورصيد افتتاحي وقيد افتتاحي وأوامر بيع وشراء."""
    from modules.customers.models.customers_model import Customer
    from modules.items.models.items_model import Item
    from modules.suppliers.models.suppliers_model import Supplier
    from modules.warehouses.models.warehouses_model import Warehouse

    tid = tenant.id
    warehouse = Warehouse(name="المستودع الرئيسي", tenant_id=tid)
    db.session.add(warehouse)
    db.session.flush()

    items = []
    for code, name, cost, price, qty, shelf_life in data["items"]:
        item = Item(name=name, normalized_name=name, code=f"{code}-{tid}", tenant_id=tid,
                    cost_price=cost, base_price=price)
        if shelf_life and hasattr(item, "shelf_life_days"):
            item.shelf_life_days = shelf_life
        db.session.add(item)
        items.append((item, cost, qty))
    customers = [Customer(name=n, phone=p, company_name=c, tenant_id=tid, status="active")
                 for n, p, c in data["customers"]]
    suppliers = [Supplier(name=n, phone=p, tenant_id=tid) for n, p in data["suppliers"]]
    db.session.add_all(customers + suppliers)
    db.session.flush()

    # رصيد افتتاحي عبر محرك المخزون (دفتر حركات بالتكلفة)
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

    for item, cost, qty in items:
        if qty:
            OperationsCoordinator.execute("receiving", {
                "item_id": item.id, "warehouse_id": warehouse.id, "qty": qty,
                "tenant_id": tid, "unit_cost": cost, "note": "رصيد افتتاحي (عرض تجريبي)",
            })
    db.session.flush()

    _seed_accounting(tid, items)

    _seed_sales_orders(tid, warehouse.id, items, customers, user)
    _seed_purchase_orders(tid, warehouse.id, items, suppliers, user)
    _seed_pos_sales(tid, warehouse.id, items, user)


def _seed_pos_sales(tid, warehouse_id, items, user):
    """مبيعات نقطة بيع موزّعة على الأيام الماضية: تاريخ استهلاك حقيقي تدعمه
    التنبيهات الذكية ونقطة الطلب وتحليل ABC (بالتكلفة من محرك المخزون)."""
    from datetime import timedelta

    from modules.pos.models.pos_model import PosSale
    from modules.inventory.services.core.operations_coordinator import OperationsCoordinator

    try:
        from modules.pos.routes.pos_routes import _auto_post_pos_journal, _next_receipt_no
        from modules.tax_compliance.services.fiscal_chain import last_sealed_hash, seal_sale
    except Exception:  # pragma: no cover - الوحدات أساسية لكن الحذر واجب في البذر
        return

    # (فهرس الصنف، كمية، قبل كم يوم)
    sales = [
        [(0, 2), (4, 1)],
        [(1, 1)],
        [(2, 3), (8, 2)],
        [(0, 1), (5, 2), (9, 1)],
        [(7, 1)],
    ]
    for day_offset, lines in enumerate(sales, start=1):
        try:
            verified = []
            subtotal = 0.0
            for idx, qty in lines:
                item, cost, _ = items[idx]
                price = float(item.base_price or 0)
                total = round(qty * price, 2)
                subtotal += total
                verified.append({"id": item.id, "code": item.code, "name": item.name, "qty": qty,
                                 "price": price, "total": total})
            sale = PosSale(tenant_id=tid, receipt_no=_next_receipt_no(tid), warehouse_id=warehouse_id,
                           cashier_id=user.id, payment_method="cash" if day_offset % 2 else "card",
                           subtotal=round(subtotal, 2), discount=0, total=round(subtotal, 2),
                           paid=round(subtotal, 2), change_due=0, items_json=verified)
            db.session.add(sale)
            db.session.flush()
            sale.created_at = datetime.utcnow() - timedelta(days=day_offset, hours=2)
            seal_sale(sale, last_sealed_hash(tid))
            for vl in verified:
                OperationsCoordinator.apply_out(item_id=vl["id"], warehouse_id=warehouse_id, qty=vl["qty"],
                                                ref_type="pos_sale", ref_id=sale.id, tenant_id=tid,
                                                note=f"صرف تلقائي نقطة البيع {sale.receipt_no}")
                from modules.inventory.models.stock_movement_model import StockMovement

                db.session.query(StockMovement).filter_by(reference_type="pos_sale", reference_id=sale.id).update(
                    {"created_at": sale.created_at})
            _auto_post_pos_journal(tid, sale, user.id)
        except Exception:
            db.session.rollback()
            current_app.logger.exception("[demo-sandbox] pos sale seed skipped")


def _seed_accounting(tid, items):
    """دليل حسابات وقيد افتتاحي: مخزون بالتكلفة + نقدية مقابل رأس المال."""
    try:
        from modules.accounting.services.accounting_service import (
            create_journal_entry, ensure_default_accounts,
        )
        from modules.accounting.models.accounting_models import Account

        ensure_default_accounts(tid)
        cash = Account.query.filter_by(tenant_id=tid, code="1101").first()
        inventory = Account.query.filter_by(tenant_id=tid, code="1104").first()
        capital = Account.query.filter_by(tenant_id=tid, code="3101").first()
        if not (cash and inventory and capital):
            return
        inventory_value = sum(cost * qty for _, cost, qty in items)
        opening_cash = 10_000_000
        create_journal_entry(
            data={"tenant_id": tid, "entry_date": None,
                  "description": "قيد افتتاحي — تأسيس الشركة (مخزون ونقدية مقابل رأس المال)"},
            lines=[
                {"account_id": inventory.id, "debit": inventory_value, "credit": 0, "description": "مخزون افتتاحي"},
                {"account_id": cash.id, "debit": opening_cash, "credit": 0, "description": "نقدية افتتاحية"},
                {"account_id": capital.id, "debit": 0, "credit": inventory_value + opening_cash, "description": "رأس المال"},
            ],
            auto_post=True, source="manual",
        )
    except Exception as exc:  # المحاسبة إثراء للعرض؛ فشلها لا يمنع الدخول
        db.session.rollback()
        current_app.logger.warning(f"[demo-sandbox] accounting seed skipped for tenant {tid}: {exc}")


def _seed_sales_orders(tid, warehouse_id, items, customers, user):
    from modules.sales_orders.services.core_service import create_sales_order
    from modules.sales_orders.services.workflow_service import approve_sales_order, submit_sales_order

    for idx, (customer_idx, lines) in enumerate(SALES_ORDERS):
        try:
            so_id = create_sales_order({
                "customer_id": customers[customer_idx].id, "warehouse_id": warehouse_id,
                "notes": "أمر بيع تجريبي", "items": [
                    {"item_id": items[i][0].id, "quantity": qty, "unit_price": items[i][0].base_price}
                    for i, qty in lines],
            })
            if idx == 0:
                if submit_sales_order(so_id).get("ok"):
                    approve_sales_order(so_id)
            elif idx == 1:
                submit_sales_order(so_id)
        except Exception as exc:
            db.session.rollback()
            current_app.logger.exception("[demo-sandbox] sales order seed skipped")


def _seed_purchase_orders(tid, warehouse_id, items, suppliers, user):
    from modules.purchase_orders.services.core_service import create_purchase_order
    from modules.purchase_orders.services.workflow_service import (
        approve_purchase_order, submit_purchase_order,
    )

    for idx, (supplier_idx, lines) in enumerate(PURCHASE_ORDERS):
        try:
            po_id = create_purchase_order({
                "order": {"supplier_id": suppliers[supplier_idx].id, "warehouse_id": warehouse_id,
                          "notes": "أمر شراء تجريبي"},
                "items": [{"item_id": items[i][0].id, "quantity": qty, "unit_price": items[i][1]}
                          for i, qty in lines],
            })
            from modules.purchase_orders.models.purchase_order_model import PurchaseOrder

            po = db.session.get(PurchaseOrder, po_id)
            po.created_by_id = user.id          # الإشعارات تقرأ منشئ الطلب
            db.session.flush()
            if idx == 0:
                if submit_purchase_order(po_id, user_id=user.id).get("ok"):
                    approve_purchase_order(po_id)
        except Exception as exc:
            db.session.rollback()
            current_app.logger.exception("[demo-sandbox] purchase order seed skipped")


def seed(tenant, user, sector):
    _seed(tenant, user, SECTORS[sector])


# ============================================================
#   دورة الحياة
# ============================================================

def _sandbox_tenants():
    from modules.tenants.models.tenant_model import Tenant

    return [t for t in Tenant.query.all() if is_sandbox_tenant(t)]


def _expired(meta):
    expires = meta.get("expires_at")
    return bool(expires) and datetime.utcnow() >= datetime.fromisoformat(expires)


def _delete_tenant(tenant):
    """يمحو بيانات الشركة ثم الشركة ومستخدمها وأدواره (الأبناء قبل الآباء)."""
    from sqlalchemy import bindparam, text

    tid = tenant.id
    wipe_tenant_data(tid)
    user_ids = [row[0] for row in db.session.execute(text("SELECT id FROM users WHERE tenant_id = :tid"), {"tid": tid})]
    role_ids = [row[0] for row in db.session.execute(text("SELECT id FROM roles WHERE tenant_id = :tid"), {"tid": tid})]
    if user_ids:
        db.session.execute(text("DELETE FROM sessions WHERE user_id IN :ids").bindparams(bindparam("ids", expanding=True)), {"ids": user_ids})
    if role_ids:
        db.session.execute(text("DELETE FROM role_permissions WHERE role_id IN :ids").bindparams(bindparam("ids", expanding=True)), {"ids": role_ids})
    if user_ids:
        db.session.execute(text("DELETE FROM user_roles WHERE user_id IN :ids").bindparams(bindparam("ids", expanding=True)), {"ids": user_ids})
    db.session.execute(text("DELETE FROM roles WHERE tenant_id = :tid"), {"tid": tid})
    db.session.execute(text("DELETE FROM users WHERE tenant_id = :tid"), {"tid": tid})
    db.session.execute(text("DELETE FROM tenants WHERE id = :tid"), {"tid": tid})
    db.session.flush()


def purge_expired():
    """يمحو حسابات العرض المنتهية. يعيد عدد ما مُحى."""
    removed = 0
    for tenant in _sandbox_tenants():
        if _expired(sandbox_meta(tenant)):
            _delete_tenant(tenant)
            removed += 1
    db.session.commit()
    return removed


def _new_tenant(sector):
    from modules.tenants.models.tenant_model import Tenant

    data = SECTORS[sector]
    tenant = Tenant(legal_name=f"{data['title']} (عرض تجريبي)", display_name=data["title"],
                    entity_type="company", country="SY", currency="SYP",
                    business_model=data["business_model"], sector=sector)
    tenant.settings_json = dict(tenant.settings_json or {})
    tenant.settings_json[SANDBOX_KEY] = {
        "sector": sector,
        "created_at": datetime.utcnow().isoformat(timespec="seconds"),
        "expires_at": (datetime.utcnow() + timedelta(hours=ttl_hours())).isoformat(timespec="seconds"),
    }
    db.session.add(tenant)
    db.session.flush()
    return tenant


def _ensure_permission_catalog():
    """يزامن دليل الصلاحيات القياسية (idempotent) حتى يملك مالك العرض كل الصلاحيات."""
    from rbac.models.permissions import Permission
    from rbac.utils.permission_map import PERMISSION_MAP

    existing = {code for (code,) in db.session.query(Permission.code).all()}
    for code, meta in PERMISSION_MAP.items():
        if code not in existing:
            db.session.add(Permission(code=code, name=code.replace("_", " ").title(),
                                     description=f"Permission: {code}",
                                     arabic_name=getattr(meta, "arabic_name", None)))
    db.session.flush()


def _new_owner_user(tenant):
    from rbac.models.permissions import Permission
    from rbac.models.roles import Role
    from rbac.models.rolepermissions import RolePermission
    from rbac.models.users import User
    from rbac.models.userroles import UserRole

    _ensure_permission_catalog()

    suffix = f"{tenant.id}{secrets.token_hex(2)}"
    user = User(username=f"demo_{suffix}", name="زائر العرض التجريبي",
                email=f"demo-{suffix}@demo.local", is_active=True, tenant_id=tenant.id)
    user.set_password(secrets.token_urlsafe(24))      # كلمة عشوائية لا تُعرض ولا تُخزَّن
    db.session.add(user)
    role = Role(name="Owner", description="مالك شركة العرض التجريبي", tenant_id=tenant.id)
    db.session.add(role)
    db.session.flush()
    perm_ids = [pid for (pid,) in db.session.query(Permission.id).all()]
    db.session.add_all([RolePermission(role_id=role.id, permission_id=pid) for pid in perm_ids])
    db.session.add(UserRole(user_id=user.id, role_id=role.id))
    db.session.flush()
    return user


def _reseed(tenant, sector):
    """يعيد ضبط شركة عرض قائمة على قطاع: محو البيانات ثم بذرها من جديد."""
    from rbac.models.users import User

    meta = sandbox_meta(tenant) or {}
    g.current_tenant_id = tenant.id
    user = User.query.filter_by(tenant_id=tenant.id).order_by(User.id.asc()).first()
    if user is None:
        user = _new_owner_user(tenant)
    wipe_tenant_data(tenant.id)
    data = SECTORS[sector]
    tenant.sector = sector
    tenant.legal_name = f"{data['title']} (عرض تجريبي)"
    tenant.display_name = data["title"]
    tenant.business_model = data["business_model"]
    meta.update({"sector": sector, "created_at": datetime.utcnow().isoformat(timespec="seconds"),
                 "expires_at": (datetime.utcnow() + timedelta(hours=ttl_hours())).isoformat(timespec="seconds"),
                 "resets": int(meta.get("resets", 0)) + 1})
    tenant.settings_json = dict(tenant.settings_json or {})
    tenant.settings_json[SANDBOX_KEY] = meta
    db.session.flush()
    from flask_login import login_user

    login_user(user)
    seed(tenant, user, sector)
    return user


def start_sandbox(sector):
    """يجهّز شركة عرض للزائر: جديدة، أو مُعاد تدويرها عند بلوغ سقف الحسابات الحية.
    يجب استدعاؤه داخل سياق طلب (البذر يعتمد على سياق المستأجر)."""
    from modules.tenants.models.tenant_model import Tenant

    sector = (sector or DEFAULT_SECTOR).strip().lower()
    if sector not in SECTORS:
        raise ValueError("unknown_sector")

    purge_expired()
    live = [t for t in _sandbox_tenants()]
    if len(live) >= max_live():
        oldest = min(live, key=lambda t: sandbox_meta(t).get("created_at", ""))
        user = _reseed(oldest, sector)
        return oldest, user

    tenant = _new_tenant(sector)
    user = _new_owner_user(tenant)
    return _seed_as(tenant, user, sector)


def _seed_as(tenant, user, sector):
    """يبذر بصفة مالك العرض داخل سياق مستأجره (الخدمات تقرأ current_user والسياق)."""
    from flask_login import login_user

    login_user(user)
    g.current_tenant_id = tenant.id
    seed(tenant, user, sector)
    return tenant, user


def reset_sandbox(tenant_id: int):
    """إعادة ضبط شركة العرض الحالية (محو البيانات وإعادة بذرها بقطاعها)."""
    from modules.tenants.models.tenant_model import Tenant

    tenant = db.session.get(Tenant, int(tenant_id))
    if tenant is None or not is_sandbox_tenant(tenant):
        raise ValueError("not_a_sandbox")
    meta = sandbox_meta(tenant)
    user = _reseed(tenant, meta.get("sector") or DEFAULT_SECTOR)
    return tenant, user
