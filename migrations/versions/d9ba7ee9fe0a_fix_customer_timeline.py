"""fix customer timeline

Revision ID: d9ba7ee9fe0a
Revises: a30d58a75f2d
Create Date: 2026-03-10 02:57:07.268656
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd9ba7ee9fe0a'
down_revision = 'a30d58a75f2d'
branch_labels = None
depends_on = None


def upgrade():
    # تعديل طول العنوان فقط
    with op.batch_alter_table('customer_timeline', schema=None) as batch_op:
        batch_op.alter_column(
            'title',
            existing_type=sa.String(length=150),
            type_=sa.String(length=255),
            existing_nullable=False
        )


def downgrade():
    # إعادة طول العنوان كما كان
    with op.batch_alter_table('customer_timeline', schema=None) as batch_op:
        batch_op.alter_column(
            'title',
            existing_type=sa.String(length=255),
            type_=sa.String(length=150),
            existing_nullable=False
        )