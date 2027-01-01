"""Stage 4 — inventory costing, movement cost and item shelf life (PR #5)

Revision ID: g1b7d3e8f2a4
Revises: f2a6c9d41b7e
Create Date: 2027-01-02

يضيف:
  items.shelf_life_days        INTEGER  — العمر الافتراضي للصنف بالأيام
  items.expiry_date            DATE     — تاريخ انتهاء صريح للصنف
  inventory.avg_unit_cost      FLOAT    — متوسط التكلفة المتحرك للرصيد
  stock_movements.unit_cost    FLOAT    — تكلفة وحدة الحركة
  stock_movements.total_cost   FLOAT    — إجمالي تكلفة الحركة

متوافق مع SQLite وPostgreSQL: الإضافة ALTER TABLE ADD COLUMN للعمود الناقص فقط،
والقيم NULL الرقمية تُثبَّت 0. idempotent: التطبيق ينفّذ الترقية نفسها عند الإقلاع
(modules/inventory/schema_upgrade.py)، فيجتاز هذا الترحيل بلا تغيير.
لا تُخترع تكلفة لماضٍ بلا مستندات. التراجع يحذف الأعمدة بـ batch (SQLite يعيد
إنشاء الجدول، PostgreSQL يحذف العمود مباشرة).
"""
from alembic import op
import sqlalchemy as sa


revision = "g1b7d3e8f2a4"
down_revision = "f2a6c9d41b7e"
branch_labels = None
depends_on = None


COLUMNS = (
    ("items", "shelf_life_days", sa.Integer(), "integer"),
    ("items", "expiry_date", sa.Date(), "date"),
    ("inventory", "avg_unit_cost", sa.Float(), "float"),
    ("stock_movements", "unit_cost", sa.Float(), "float"),
    ("stock_movements", "total_cost", sa.Float(), "float"),
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    for table, column, ddl, kind in COLUMNS:
        if table not in existing_tables:
            continue
        if column not in {c["name"] for c in inspector.get_columns(table)}:
            op.add_column(table, sa.Column(column, ddl, nullable=True))
        if kind == "float":
            bind.execute(sa.text(f"UPDATE {table} SET {column} = 0 WHERE {column} IS NULL"))


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    # SQLite يعيد إنشاء الجدول في batch، وitems جدول أب لصفوف قائمة: فحص المفاتيح
    # الأجنبية يُعطَّل على الاتصال قبل العملية ويُعاد بعدها (لا يؤثر في PostgreSQL).
    sqlite = bind.dialect.name == "sqlite"
    if sqlite:
        op.execute(sa.text("PRAGMA foreign_keys=OFF"))
    try:
        for table, column, _ddl, _kind in reversed(COLUMNS):
            if table not in existing_tables:
                continue
            if column not in {c["name"] for c in inspector.get_columns(table)}:
                continue
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.drop_column(column)
    finally:
        if sqlite:
            op.execute(sa.text("PRAGMA foreign_keys=ON"))
