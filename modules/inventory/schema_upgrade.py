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


# ============================================================
#   المرحلة 6 — فهارس الجداول الأكثر استعلامًا (أداء آلاف الفواتير)
# ============================================================
# فهارس مركّبة تبدأ بالمستأجر لأن كل استعلام في النظام مفلتر على tenant_id،
# وتنتهي بالعمود المستخدم في التجميع/الفرجحة/النطاق. CREATE INDEX IF NOT EXISTS
# يعمل على SQLite وPostgreSQL، ووجود الفهرس يُفحص أولًا فلا يُنفَّذ DDL بلا داعٍ.
# الترحيل المكافئ: h3c8e2f1a5b6 (migrations/versions) يستورد القائمة نفسها.

HOT_INDEXES = (
    ("stock_movements", "ix_sm_tenant_item_wh_created", ("tenant_id", "item_id", "warehouse_id", "created_at")),
    ("stock_movements", "ix_sm_tenant_wh_created", ("tenant_id", "warehouse_id", "created_at")),
    ("stock_movements", "ix_sm_tenant_created", ("tenant_id", "created_at")),
    ("stock_movements", "ix_sm_reference", ("reference_type", "reference_id")),
    ("purchase_order_items", "ix_poi_item", ("item_id",)),
    ("sales_order_items", "ix_soi_order_item", ("sales_order_id", "item_id")),
    ("sales_order_items", "ix_soi_item", ("item_id",)),
    ("financial_transactions", "ix_financial_transactions_tenant_id", ("tenant_id",)),
    ("items", "ix_items_tenant_status_name", ("tenant_id", "status", "name")),
    ("sales_orders", "ix_sales_orders_tenant_status", ("tenant_id", "status")),
    ("sales_orders", "ix_sales_orders_tenant_customer", ("tenant_id", "customer_id")),
    ("sales_orders", "ix_sales_orders_tenant_order_date", ("tenant_id", "order_date")),
    ("inventory", "ix_inventory_tenant_wh", ("tenant_id", "warehouse_id")),
    ("customers", "ix_customers_tenant_name", ("tenant_id", "name")),
    ("suppliers", "ix_suppliers_tenant_name", ("tenant_id", "name")),
    ("acc_journal_entries", "ix_acc_journal_entries_tenant_date", ("tenant_id", "entry_date")),
    ("acc_journal_entry_lines", "ix_acc_journal_entry_lines_account", ("account_id",)),
    ("pos_sales", "ix_pos_sales_tenant_created", ("tenant_id", "created_at")),
    ("purchase_orders", "ix_purchase_orders_tenant_supplier", ("tenant_id", "supplier_id")),
    ("purchase_orders", "ix_purchase_orders_tenant_order_date", ("tenant_id", "order_date")),
    ("receiving_headers", "ix_receiving_headers_po", ("po_id",)),
    ("receiving_lines", "ix_receiving_lines_header", ("header_id",)),
)


def _index_names(inspector, table):
    names = set()
    for idx in inspector.get_indexes(table):
        name = idx["name"] if isinstance(idx, dict) else getattr(idx, "name", None)
        if name:
            names.add(name)
    return names


def ensure_hot_indexes(bind=None) -> dict:
    """يُنشئ الفهارس الناقصة على الجداول الساخنة (idempotent). يُرجع {"created": [...]}."""
    if bind is None:
        bind = db.get_engine()

    report = {"created": []}

    def _run(conn) -> None:
        inspector = inspect(conn)
        existing_tables = set(inspector.get_table_names())
        for table, name, columns in HOT_INDEXES:
            if table not in existing_tables:
                continue
            table_columns = {c["name"] for c in inspector.get_columns(table)}
            if not set(columns) <= table_columns:
                continue
            if name in _index_names(inspector, table):
                continue
            cols = ", ".join(columns)
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({cols})"))
            report["created"].append(name)

    if isinstance(bind, Engine):
        with bind.begin() as conn:
            _run(conn)
    else:
        _run(bind)
    return report
