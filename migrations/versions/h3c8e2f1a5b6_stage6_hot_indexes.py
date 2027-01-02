"""Stage 6 — hot-table composite indexes for scale (PR #7)

Revision ID: h3c8e2f1a5b6
Revises: g1b7d3e8f2a4
Create Date: 2027-01-02

يُنشئ فهارسًا مركّبة على الجداول الأكثر استعلامًا (حركات المخزون، بنود أوامر
البيع والشراء، الأصناف، الفواتير، كشوف المحاسبة، نقاط البيع) تبدأ بالمستأجر
لأن كل استعلام مفلتر على tenant_id. القائمة مصدرها الوحيد
modules/inventory/schema_upgrade.HOT_INDEXES، والتطبيق ينفّذها عند الإقلاع
(ensure_hot_indexes) فيجتاز هذا الترحيل بلا تغيير. CREATE INDEX IF NOT EXISTS و
DROP INDEX IF EXISTS يعملان على SQLite وPostgreSQL؛ التراجع لا يمس البيانات.
"""
from alembic import op
import sqlalchemy as sa

from modules.inventory.schema_upgrade import HOT_INDEXES


revision = "h3c8e2f1a5b6"
down_revision = "g1b7d3e8f2a4"
branch_labels = None
depends_on = None


def _existing_tables(inspector):
    return set(inspector.get_table_names())


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = _existing_tables(inspector)
    for table, name, columns in HOT_INDEXES:
        if table not in tables:
            continue
        if not set(columns) <= {c["name"] for c in inspector.get_columns(table)}:
            continue
        cols = ", ".join(columns)
        op.execute(sa.text(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({cols})"))


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = _existing_tables(inspector)
    for table, name, _columns in HOT_INDEXES:
        if table not in tables:
            continue
        op.execute(sa.text(f"DROP INDEX IF EXISTS {name}"))
