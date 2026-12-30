"""
ترحيل آمن (Idempotent) لإضافة أعمدة الـ SaaS والتكيّف إلى جدول tenants
يعمل على SQLite وPostgreSQL معاً دون فقدان أي بيانات.

الاستخدام:
    python scripts/migrate_saas_fields.py
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import inspect, text
from app import app
from extensions import db


def run():
    with app.app_context():
        engine = db.get_engine()
        dialect = engine.dialect.name
        inspector = inspect(engine)

        if "tenants" not in inspector.get_table_names():
            print("⚠ جدول tenants غير موجود — سيتم إنشاؤه عبر db.create_all()")
            db.create_all()
            return

        existing = {col["name"] for col in inspector.get_columns("tenants")}
        json_type = "JSONB" if dialect == "postgresql" else "TEXT"

        columns = [
            ("plan", "VARCHAR(40) DEFAULT 'starter'"),
            ("status", "VARCHAR(30) DEFAULT 'active'"),
            ("complexity_tier", "VARCHAR(30) DEFAULT 'smb'"),
            ("max_users", "INTEGER DEFAULT 10"),
            ("active_modules", json_type),
            ("terminology", json_type),
        ]

        added = 0
        with engine.begin() as conn:
            for name, ddl in columns:
                if name in existing:
                    continue
                conn.execute(text(f"ALTER TABLE tenants ADD COLUMN {name} {ddl}"))
                print(f"✅ تمت إضافة العمود: {name}")
                added += 1

        if added == 0:
            print("✓ جميع أعمدة SaaS موجودة مسبقاً — لا حاجة لتعديل.")
        else:
            print(f"🎉 اكتمل الترحيل بنجاح ({added} أعمدة جديدة) على {dialect}.")


if __name__ == "__main__":
    run()
