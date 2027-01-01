# -*- coding: utf-8 -*-
"""
modules/inventory/schema_upgrade.py — ترقية آمنة عند الإقلاع لأعمدة المرحلة 4
(صرامة القلب المحاسبي والمخزني).

الأعمدة:
  items.shelf_life_days            INTEGER  — العمر الافتراضي للصنف بالأيام
  items.expiry_date                DATE     — تاريخ انتهاء صريح للصنف
  inventory.avg_unit_cost          FLOAT    — متوسط التكلفة المتحرك للرصيد
  stock_movements.unit_cost        FLOAT    — تكلفة وحدة الحركة
  stock_movements.total_cost       FLOAT    — إجمالي تكلفة الحركة

المخطط: العمود الناقص يُضاف (DDL بسيط يعمل على SQLite وPostgreSQL). البيانات:
القيم NULL في الأعمدة الرقمية الجديدة تُثبَّت على 0 (رصيد قديم بلا متوسط تكلفة
يعني «غير مقيَّم»؛ لا تُخترع تكلفة لماضٍ بلا مستندات). idempotent: التشغيل
المتكرر لا يغيّر شيئاً ولا تُحذف بيانات. تُستدعى من app.py وwsgi.py بعد create_all.

ترحيل Alembic المكافئ: g1b7d3e8f2a4 (migrations/versions) — يمرّ بلا تغيير إذا
سبقته هذه الترقية.
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from extensions import db

# (الجدول، العمود، DDL، نوع SQLAlchemy للمقارنة)
COLUMNS = (
    ("items", "shelf_life_days", "INTEGER", "integer"),
    ("items", "expiry_date", "DATE", "date"),
    ("inventory", "avg_unit_cost", "FLOAT", "float"),
    ("stock_movements", "unit_cost", "FLOAT", "float"),
    ("stock_movements", "total_cost", "FLOAT", "float"),
)


def upgrade_inventory_costing_schema(bind=None) -> dict:
    """يضيف الأعمدة الناقصة ويثبّت NULL الرقمية على 0.

    bind: Engine أو Connection — الافتراضي محرك التطبيق.
    يُرجع: {"columns_added": ["جدول.عمود", ...], "backfilled": {جدول.عمود: عدد}}
    """
    if bind is None:
        bind = db.get_engine()
    report = {"columns_added": [], "backfilled": {}}

    def _run(conn) -> None:
        inspector = inspect(conn)
        existing_tables = set(inspector.get_table_names())
        existing = {
            table: {c["name"] for c in inspector.get_columns(table)}
            for table, _, _, _ in COLUMNS if table in existing_tables
        }
        for table, column, ddl, _ in COLUMNS:
            if table not in existing_tables:
                continue
            if column not in existing.get(table, set()):
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
                report["columns_added"].append(f"{table}.{column}")
                existing.setdefault(table, set()).add(column)

        for table, column, _, kind in COLUMNS:
            if kind != "float" or table not in existing_tables or column not in existing.get(table, set()):
                continue
            result = conn.execute(
                text(f"UPDATE {table} SET {column} = 0 WHERE {column} IS NULL")
            )
            if result.rowcount:
                report["backfilled"][f"{table}.{column}"] = int(result.rowcount)

    if isinstance(bind, Engine):
        # Engine: كل شيء في معاملة واحدة (DDL وDML)
        with bind.begin() as conn:
            _run(conn)
    else:
        _run(bind)
    return report
