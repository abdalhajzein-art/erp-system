"""add normalized_name column to items table"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7b62add71fa6'
down_revision = '654af0e48386'   # ← هذا الصحيح
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'items',
        sa.Column('normalized_name', sa.String(length=255), index=True)
    )


def downgrade():
    op.drop_column('items', 'normalized_name')