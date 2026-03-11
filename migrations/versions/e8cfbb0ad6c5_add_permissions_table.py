"""add permissions table

Revision ID: e8cfbb0ad6c5
Revises: d9ba7ee9fe0a
Create Date: 2026-03-10 06:20:08.808195

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'e8cfbb0ad6c5'
down_revision = 'd9ba7ee9fe0a'
branch_labels = None
depends_on = None


def upgrade():
    # جدول permissions موجود مسبقًا — لا ننشئه
    # جدول rolepermissions قد يكون موجودًا — ننشئه فقط إذا لم يكن موجودًا
    try:
        op.create_table(
            'rolepermissions',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('role_id', sa.Integer(), sa.ForeignKey('roles.id')),
            sa.Column('permission_id', sa.Integer(), sa.ForeignKey('permissions.id'))
        )
    except Exception:
        # إذا كان الجدول موجودًا، نتجاهل الخطأ
        pass


def downgrade():
    # لا نحذف أي شيء حتى لا نخرب قاعدة البيانات
    pass