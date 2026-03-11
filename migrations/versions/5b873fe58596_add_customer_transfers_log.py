"""add customer_transfers_log"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5b873fe58596'
down_revision = '7b62add71fa6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'customer_transfers_log',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('old_customer_id', sa.Integer(), nullable=False),
        sa.Column('new_customer_id', sa.Integer(), nullable=False),
        sa.Column('orders_count', sa.Integer(), nullable=False, server_default="0"),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table('customer_transfers_log')