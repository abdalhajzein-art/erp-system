# -*- coding: utf-8 -*-
"""
نقطة دخول الإنتاج (gunicorn / WSGI)

الاستخدام:
  gunicorn wsgi:app --bind 0.0.0.0:$PORT

عند الإقلاع:
  1. يضمن وجود مجلد قاعدة البيانات المحلية (إن لم تُضبط قاعدة خارجية)
  2. ينشئ الجداول إذا كانت القاعدة فارغة
  3. ينفّذ التهيئة التجريبية (scripts/bootstrap_demo) على القاعدة الفارغة
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

# --- قاعدة بيانات محلية افتراضية إذا لم تُضبط قاعدة خارجية ---
if not any(k in os.environ for k in (
    "SQLALCHEMY_DATABASE_URI", "DATABASE_URL", "DATABASE_URL_INTERNAL",
    "POSTGRES_URL", "POSTGRESQL_URL",
)):
    _instance = os.path.join(BASE_DIR, "instance")
    os.makedirs(_instance, exist_ok=True)

from app import create_app
from extensions import db

app = create_app()

with app.app_context():
    # إنشاء الجداول الناقصة (create_all آمنة للتنفيذ المتكرر)
    try:
        db.create_all()
    except Exception as e:
        print(f"⚠ تعذر إنشاء الجداول: {e}")

    # ترقية نطاق المستأجر للجداول المتبقية (idempotent — مطابق لما في app.py):
    # tenant_id + فهرسه لـ receiving_headers/receiving_lines/notifications/transactions
    # مع نسب الصفوف القائمة إلى شركاتها، قبل أي استعلام ORM عليها.
    try:
        from modules.tenants.tenant_isolation_upgrade import upgrade_tenant_isolation_schema

        scope = upgrade_tenant_isolation_schema()
        if scope["columns_added"]:
            print(f"🧱 عزل المستأجرين: أُضيف عمود tenant_id إلى: {', '.join(scope['columns_added'])}")
        if scope["backfilled"]:
            repaired = ", ".join(f"{t}={n}" for t, n in scope["backfilled"].items())
            print(f"🧱 عزل المستأجرين: نُسبت صفوف قائمة إلى شركاتها: {repaired}")
        if scope["unresolved"]:
            left = ", ".join(f"{t}={n}" for t, n in scope["unresolved"].items())
            print(f"⚠ عزل المستأجرين: صفوف بلا شركة بعد الترميم (مراجعة يدوية): {left}")
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        print(f"⚠ تخطي ترقية نطاق المستأجر: {e}")

    # ترقية أعمدة التكلفة والعمر الافتراضي (المرحلة 4 — idempotent، مطابق لما في app.py):
    # items.shelf_life_days/expiry_date، inventory.avg_unit_cost،
    # stock_movements.unit_cost/total_cost — قبل أي استعلام ORM عليها.
    try:
        from modules.inventory.schema_upgrade import upgrade_inventory_costing_schema

        costing = upgrade_inventory_costing_schema()
        if costing["columns_added"]:
            print(f"🧮 التكلفة: أُضيفت الأعمدة: {', '.join(costing['columns_added'])}")
        if costing["backfilled"]:
            zeroed = ", ".join(f"{c}={n}" for c, n in costing["backfilled"].items())
            print(f"🧮 التكلفة: قيم فارغة ثُبّتت على صفر: {zeroed}")
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        print(f"⚠ تخطي ترقية أعمدة التكلفة: {e}")
    try:
        from modules.inventory.schema_upgrade import ensure_hot_indexes

        hot = ensure_hot_indexes()
        if hot["created"]:
            print(f"⚡ الأداء: أُنشئت الفهارس: {', '.join(hot['created'])}")
    except Exception as e:
        db.session.rollback()
        print(f"⚠ تخطي إنشاء فهارس الأداء: {e}")

    # مزامنة الصلاحيات (idempotent — يضيف صلاحيات الوحدات الجديدة للقواعد القائمة)
    try:
        from rbac.utils.permission_map import sync_permissions_to_db
        sync_permissions_to_db()
    except Exception as e:
        print(f"⚠ تخطي مزامنة الصلاحيات: {e}")

    # دور admin يملك دائماً كل الصلاحيات (idempotent)
    # بدون هذه الخطوة تظهر صلاحيات الوحدات الجديدة لاحقاً بلا ربط، فيرى مدير المنشأة 403 على صفحات جديدة
    try:
        from rbac.models.roles import Role
        from rbac.models.permissions import Permission
        from rbac.models.rolepermissions import RolePermission
        all_perms = Permission.query.all()
        # أدوار الإدارة العليا (admin / Owner بأي صيغة) تملك كل الصلاحيات دائماً
        super_roles = [r for r in Role.query.all() if (r.name or "").strip().lower() in ("admin", "owner", "administrator", "مدير النظام")]
        for role in super_roles:
            granted = {rp.permission_id for rp in RolePermission.query.filter_by(role_id=role.id).all()}
            missing = [p for p in all_perms if p.id not in granted]
            for perm in missing:
                db.session.add(RolePermission(role_id=role.id, permission_id=perm.id))
            if missing:
                db.session.commit()
                print(f"✔ Role '{role.name}': granted {len(missing)} new permission(s)")
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        print(f"⚠ تخطي منح صلاحيات admin: {e}")

    # تهيئة بيانات العرض فقط عند طلبها صراحةً؛ لا حسابات افتراضية في الإقلاع
    try:
        from scripts.bootstrap_demo import bootstrap_if_empty, demo_bootstrap_enabled
        if demo_bootstrap_enabled():
            bootstrap_if_empty()
    except Exception as e:
        print(f"⚠ تخطي التهيئة التجريبية: {e}")

    # ترقية تلقائية لأعمدة SaaS في جدول tenants (idempotent — تمنع خطأ 500 على النشر التلقائي)
    try:
        from sqlalchemy import inspect, text
        eng = db.get_engine()
        insp = inspect(eng)
        if "tenants" in insp.get_table_names():
            existing_cols = {c["name"] for c in insp.get_columns("tenants")}
            json_type = "JSONB" if eng.dialect.name == "postgresql" else "TEXT"
            for col_name, col_ddl in [
                ("sector", "VARCHAR(120)"),
                ("sub_sector", "VARCHAR(120)"),
                ("dna_json", json_type),
                ("plan", "VARCHAR(40) DEFAULT 'starter'"),
                ("status", "VARCHAR(30) DEFAULT 'active'"),
                ("complexity_tier", "VARCHAR(30) DEFAULT 'smb'"),
                ("max_users", "INTEGER DEFAULT 10"),
                ("active_modules", json_type),
                ("terminology", json_type),
            ]:
                if col_name not in existing_cols:
                    with eng.begin() as conn:
                        conn.execute(text(f"ALTER TABLE tenants ADD COLUMN {col_name} {col_ddl}"))

        # حقول قطاع الصنف الديناميكية (المرحلة 3 — مطابق لما في app.py)
        if "items" in insp.get_table_names():
            item_json = "JSONB" if eng.dialect.name == "postgresql" else "TEXT"
            item_cols = {c["name"] for c in insp.get_columns("items")}
            if "dynamic_fields" not in item_cols:
                with eng.begin() as conn:
                    conn.execute(text(f"ALTER TABLE items ADD COLUMN dynamic_fields {item_json}"))
    except Exception as e:
        print(f"⚠ تخطي ترقية أعمدة SaaS: {e}")

    # ترميم حقيقة الـ DNA للشركات القائمة (idempotent — بعد ضمان الأعمدة أعلاه)
    try:
        from core.dna.context import backfill_dna_columns
        repaired_dna = backfill_dna_columns()
        if repaired_dna:
            print(f"🧬 ترميم الـ DNA: مُلئت أعمدة القطاع لـ {repaired_dna} شركة قائمة")
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        print(f"⚠ تخطي ترميم أعمدة الـ DNA: {e}")

    # تنظيف بيانات الاعتماد من settings_json["dna"] للشركات القائمة (idempotent)
    try:
        from core.dna.context import scrub_dna_state_credentials
        scrubbed = scrub_dna_state_credentials()
        if scrubbed:
            print(f"🔒 تنظيف بيانات الاعتماد: نُظّفت حالة الـ DNA لـ {scrubbed} شركة قائمة")
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        print(f"⚠ تخطي تنظيف بيانات الاعتماد: {e}")
