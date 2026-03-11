"""ERP Inventory Upgrade

Revision ID: a30d58a75f2d
Revises: 5b873fe58596
Create Date: 2026-03-09 22:44:59.029860
"""

from alembic import op
import sqlalchemy as sa

revision = 'a30d58a75f2d'
down_revision = '5b873fe58596'
branch_labels = None
depends_on = None


def upgrade():

    # customer_files
    with op.batch_alter_table('customer_files', schema=None):
        pass

    # customer_transfers_log
    with op.batch_alter_table('customer_transfers_log', schema=None) as batch_op:
        batch_op.alter_column(
            'orders_count',
            existing_type=sa.INTEGER(),
            nullable=True
        )
        batch_op.alter_column(
            'created_at',
            existing_type=sa.DATETIME(),
            nullable=True
        )

    # inventory
    with op.batch_alter_table('inventory', schema=None) as batch_op:
        batch_op.add_column(sa.Column('on_hand', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('reserved', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('incoming', sa.Float(), nullable=True))
        batch_op.drop_column('quantity')

    # items
    with op.batch_alter_table('items', schema=None) as batch_op:
        batch_op.drop_column('attributes_json')
        batch_op.drop_column('units_json')

    # purchase_order_files
    with op.batch_alter_table('purchase_order_files', schema=None) as batch_op:
        batch_op.alter_column(
            'id',
            existing_type=sa.INTEGER(),
            nullable=False,
            autoincrement=True
        )
        batch_op.alter_column(
            'filename',
            existing_type=sa.TEXT(),
            type_=sa.String(length=255)
        )
        batch_op.alter_column(
            'url',
            existing_type=sa.TEXT(),
            type_=sa.String(length=500)
        )

    # purchase_order_items
    with op.batch_alter_table('purchase_order_items', schema=None) as batch_op:
        batch_op.alter_column(
            'unit',
            existing_type=sa.TEXT(),
            type_=sa.String(length=20)
        )
        batch_op.alter_column(
            'discount',
            existing_type=sa.REAL(),
            type_=sa.Float()
        )
        batch_op.alter_column(
            'tax_rate',
            existing_type=sa.REAL(),
            type_=sa.Float()
        )
        batch_op.alter_column(
            'tax_amount',
            existing_type=sa.REAL(),
            type_=sa.Float()
        )
        batch_op.drop_column('total')

    # purchase_order_timeline
    with op.batch_alter_table('purchase_order_timeline', schema=None) as batch_op:
        batch_op.alter_column(
            'id',
            existing_type=sa.INTEGER(),
            nullable=False,
            autoincrement=True
        )
        batch_op.alter_column(
            'action',
            existing_type=sa.TEXT(),
            type_=sa.String(length=255)
        )

    # purchase_orders
    with op.batch_alter_table('purchase_orders', schema=None) as batch_op:
        batch_op.alter_column(
            'po_number',
            existing_type=sa.TEXT(),
            type_=sa.String(length=50),
            nullable=True
        )
        batch_op.alter_column(
            'po_type',
            existing_type=sa.TEXT(),
            type_=sa.String(length=20),
            nullable=True
        )
        batch_op.alter_column(
            'currency',
            existing_type=sa.TEXT(),
            type_=sa.String(length=10),
            nullable=True
        )
        batch_op.alter_column(
            'exchange_rate',
            existing_type=sa.REAL(),
            type_=sa.Float(),
            nullable=True
        )
        batch_op.alter_column(
            'discount',
            existing_type=sa.REAL(),
            type_=sa.Float(),
            nullable=True
        )
        batch_op.alter_column(
            'tax_rate',
            existing_type=sa.REAL(),
            type_=sa.Float(),
            nullable=True
        )
        batch_op.alter_column(
            'tax_amount',
            existing_type=sa.REAL(),
            type_=sa.Float(),
            nullable=True
        )
        batch_op.alter_column(
            'grand_total',
            existing_type=sa.REAL(),
            type_=sa.Float(),
            nullable=True
        )
        batch_op.alter_column(
            'base_amount',
            existing_type=sa.REAL(),
            type_=sa.Float(),
            nullable=True
        )
        batch_op.alter_column(
            'payment_terms',
            existing_type=sa.TEXT(),
            type_=sa.String(length=20),
            nullable=True
        )
        batch_op.alter_column(
            'approved_at',
            existing_type=sa.TEXT(),
            type_=sa.DateTime(),
            nullable=True
        )

    # sales_order_items
    with op.batch_alter_table('sales_order_items', schema=None):
        pass

    # sales_orders
    with op.batch_alter_table('sales_orders', schema=None):
        pass

    # stock_movements
    with op.batch_alter_table('stock_movements', schema=None) as batch_op:
        batch_op.add_column(sa.Column('reference_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('reference_type', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('reservation_token', sa.String(length=100), nullable=True))
        batch_op.alter_column(
            'movement_type',
            existing_type=sa.VARCHAR(length=20),
            nullable=False
        )


def downgrade():
    pass