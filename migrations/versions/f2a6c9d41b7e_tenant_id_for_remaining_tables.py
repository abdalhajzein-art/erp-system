"""tenant_id for the remaining tenant-scoped tables (PR #4, stage 3)

Revision ID: f2a6c9d41b7e
Revises: c8e4a1d2b901
Create Date: 2027-01-02

يضيف أيضاً items.dynamic_fields (JSON) لحقول قطاع الصنف الديناميكية.

يضيف عمود tenant_id (INTEGER قابل للتفريغ) وفهرسه إلى:
receiving_headers، receiving_lines، notifications، transactions
ثم ينسب الصفوف القائمة إلى شركتها من السجل الأبوي (أمر الشراء / رأس
الاستلام / المستلم). transactions بلا مرجع: تُنسب إلى الشركة الوحيدة إن كانت
القاعدة أحادية الشركة وإلا تبقى NULL. idempotent: العمود الموجود يُتخطى،
والصف المنسوب لا يُمسّ. التطبيق ينفّذ الترقية نفسها عند الإقلاع
(modules/tenants/tenant_isolation_upgrade.py)، فيجتاز هذا الترحيل بلا تغيير.
"""
from alembic import op
import sqlalchemy as sa


revision = "f2a6c9d41b7e"
down_revision = "c8e4a1d2b901"
branch_labels = None
depends_on = None


TABLES = ("receiving_headers", "receiving_lines", "notifications", "transactions")

# (الجدول، [(الجدول الأب، عمود الارتباط في الابن) بالترتيب]) — الرأس قبل السطور
DERIVATIONS = (
    ("receiving_headers", (("purchase_orders", "po_id"), ("suppliers", "supplier_id"), ("warehouses", "warehouse_id"))),
    ("receiving_lines", (("receiving_headers", "header_id"), ("items", "item_id"))),
    ("notifications", (("users", "user_id"),)),
    ("transactions", ()),
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())
    for table in TABLES:
        if table not in existing:
            continue
        columns = {column["name"] for column in inspector.get_columns(table)}
        if "tenant_id" not in columns:
            op.add_column(table, sa.Column("tenant_id", sa.Integer(), nullable=True))
        index_name = f"ix_{table}_tenant_id"
        if index_name not in {ix["name"] for ix in inspector.get_indexes(table)}:
            op.create_index(index_name, table, ["tenant_id"])

    # حقول قطاع الصنف الديناميكية (المرحلة 3): items.dynamic_fields
    if "items" in existing and "dynamic_fields" not in {c["name"] for c in inspector.get_columns("items")}:
        op.add_column("items", sa.Column("dynamic_fields", sa.JSON(), nullable=True))

    metadata = sa.MetaData()
    sa.MetaData.reflect(metadata, bind=bind)
    tables = metadata.tables

    def backfill(table, sources):
        if table not in tables or "tenant_id" not in tables[table].c:
            return
        child = tables[table]
        for parent_name, fk in sources:
            parent = tables.get(parent_name)
            if parent is None or "tenant_id" not in parent.c or fk not in child.c:
                continue
            bind.execute(
                sa.update(child)
                .where(child.c.tenant_id.is_(None))
                .values(tenant_id=sa.select(parent.c.tenant_id).where(parent.c.id == child.c[fk]).scalar_subquery())
            )

    for table, sources in DERIVATIONS:
        backfill(table, sources)

    transactions = tables.get("transactions")
    tenants = tables.get("tenants")
    if transactions is not None and tenants is not None and "tenant_id" in transactions.c:
        if bind.execute(sa.select(sa.func.count()).select_from(tenants)).scalar() == 1:
            only_tenant = bind.execute(sa.select(tenants.c.id)).scalar()
            bind.execute(
                sa.update(transactions).where(transactions.c.tenant_id.is_(None)).values(tenant_id=only_tenant)
            )


def downgrade():
    # batch: SQLite يعيد إنشاء الجدول، PostgreSQL يحذف العمود مباشرة
    inspector = sa.inspect(op.get_bind())
    existing = set(inspector.get_table_names())
    for table in TABLES:
        if table not in existing:
            continue
        columns = {column["name"] for column in inspector.get_columns(table)}
        if "tenant_id" not in columns:
            continue
        index_name = f"ix_{table}_tenant_id"
        if index_name in {ix["name"] for ix in inspector.get_indexes(table)}:
            op.drop_index(index_name, table_name=table)
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column("tenant_id")

    if "items" in existing and "dynamic_fields" in {c["name"] for c in inspector.get_columns("items")}:
        with op.batch_alter_table("items", schema=None) as batch_op:
            batch_op.drop_column("dynamic_fields")
