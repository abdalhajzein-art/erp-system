# -*- coding: utf-8 -*-
"""
modules/tenants/tenant_isolation_upgrade.py — ترقية نطاق المستأجر للجداول
التي نشأت بلا عمود tenant_id (PR #4، المرحلة 3).

الجداول: receiving_headers، receiving_lines، notifications، transactions.

المخطط: يُضاف العمود ``tenant_id`` (INTEGER قابل للتفريغ) وفهرسه إن نقصا.
البيانات: تُشتق قيمة كل صف قائم من سجله الأبوي بالترتيب:
  - receiving_headers  ← أمر الشراء (po_id)، وإلا المورد، وإلا المستودع
  - receiving_lines    ← رأس مستند الاستلام (header_id)، وإلا الصنف
  - notifications      ← المستلم (user_id)
  - transactions       لا مرجع فيها إطلاقاً: تُنسب إلى الشركة الوحيدة إن كانت القاعدة
                        أحادية الشركة، وإلا تبقى NULL (لا تُخمَّن شركة).
الصفوف الجديدة لا تحتاج هذا الترميم: تُشتق قيمتها عند الإدراج (أحداث before_insert
في النماذج) أو من سياق الطلب (خطاف before_flush في app.py).

idempotent: التشغيل المتكرر لا يغيّر شيئاً. لا يُحذف عمود ولا صف ولا تُطبع بيانات
شخصية — الأعداد فقط. متوافق مع SQLite وPostgreSQL (DDL بسيط + UPDATE باستعلام فرعي
مرتبط يعمل على المحركين). يُستدعى من app.py وwsgi.py عند الإقلاع.
"""
from sqlalchemy import func, inspect, select, text, update
from sqlalchemy.engine import Engine

from extensions import db

TENANT_COLUMN = "tenant_id"

# (الجدول، [(الجدول الأب، عمود الارتباط في الابن) بالترتيب]) — الرأس قبل السطور
DERIVATIONS = (
    ("receiving_headers", (("purchase_orders", "po_id"), ("suppliers", "supplier_id"), ("warehouses", "warehouse_id"))),
    ("receiving_lines", (("receiving_headers", "header_id"), ("items", "item_id"))),
    ("notifications", (("users", "user_id"),)),
    ("transactions", ()),
)


def _index_name(table: str) -> str:
    return f"ix_{table}_{TENANT_COLUMN}"


def upgrade_tenant_isolation_schema(bind=None) -> dict:
    """يضيف عمود tenant_id وفهرسه للجداول الأربعة إن نقصا ثم يملأ الصفوف القائمة.

    bind: اتصال قاعدة (Engine أو Connection) — الافتراضي محرك التطبيق.
    يُرجع: {"columns_added": [...], "backfilled": {جدول: عدد}, "unresolved": {جدول: عدد}}
    """
    if bind is None:
        bind = db.get_engine()
    metadata = db.metadata
    report = {"columns_added": [], "backfilled": {}, "unresolved": {}}

    def _run(conn) -> None:
        inspector = inspect(conn)
        existing_tables = set(inspector.get_table_names())

        for table, _ in DERIVATIONS:
            if table not in existing_tables:
                continue
            columns = {c["name"] for c in inspector.get_columns(table)}
            if TENANT_COLUMN not in columns:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {TENANT_COLUMN} INTEGER"))
                report["columns_added"].append(table)
            conn.execute(
                text(f"CREATE INDEX IF NOT EXISTS {_index_name(table)} ON {table} ({TENANT_COLUMN})")
            )

        def backfill(table: str, sources) -> None:
            if table not in existing_tables:
                return
            child = metadata.tables[table]
            if TENANT_COLUMN not in child.c:
                return
            for parent_name, fk in sources:
                parent = metadata.tables.get(parent_name)
                if parent is None or TENANT_COLUMN not in parent.c or fk not in child.c:
                    continue
                result = conn.execute(
                    update(child)
                    .where(child.c[TENANT_COLUMN].is_(None))
                    .values(tenant_id=select(parent.c[TENANT_COLUMN]).where(parent.c.id == child.c[fk]).scalar_subquery())
                )
                if result.rowcount:
                    report["backfilled"][table] = report["backfilled"].get(table, 0) + int(result.rowcount)

        for table, sources in DERIVATIONS:
            backfill(table, sources)

        # transactions بلا مرجع: قاعدة أحادية الشركة فقط (لا يوجد شركة أخرى تُخلط بها)
        transactions = metadata.tables.get("transactions")
        tenants = metadata.tables.get("tenants")
        if (
            transactions is not None
            and tenants is not None
            and "transactions" in existing_tables
            and TENANT_COLUMN in transactions.c
        ):
            remaining = conn.execute(
                select(func.count()).select_from(transactions).where(transactions.c[TENANT_COLUMN].is_(None))
            ).scalar()
            if remaining:
                tenant_count = conn.execute(select(func.count()).select_from(tenants)).scalar()
                only_tenant = conn.execute(select(tenants.c.id)).scalar() if tenant_count == 1 else None
                if only_tenant is not None:
                    result = conn.execute(
                        update(transactions).where(transactions.c[TENANT_COLUMN].is_(None)).values(tenant_id=only_tenant)
                    )
                    report["backfilled"]["transactions"] = int(result.rowcount or 0)
                else:
                    report["unresolved"]["transactions"] = int(remaining)

        # صفوف بقيت بلا مستأجر بعد الترميم (أبواب مفقودة أو قاعدة متعددة الشركات).
        # إشعارات مالك المنصة مستواها NULL بحكم تعريفه (لا شركة له) فلا تُحسب.
        for table, _ in DERIVATIONS:
            if table == "transactions" or table not in existing_tables:
                continue
            child = metadata.tables.get(table)
            if child is None or TENANT_COLUMN not in child.c:
                continue
            condition = child.c[TENANT_COLUMN].is_(None)
            if table == "notifications" and "users" in metadata.tables:
                users = metadata.tables["users"]
                condition = condition & child.c.user_id.in_(
                    select(users.c.id).where(users.c[TENANT_COLUMN].is_not(None))
                )
            left = conn.execute(select(func.count()).select_from(child).where(condition)).scalar()
            if left:
                report["unresolved"][table] = int(left)

    if isinstance(bind, Engine):
        # Engine: كل شيء في معاملة واحدة (DDL وDML)
        with bind.begin() as conn:
            _run(conn)
    else:
        _run(bind)
    return report
