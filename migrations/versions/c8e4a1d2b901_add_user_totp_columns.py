"""add TOTP columns to users

Revision ID: c8e4a1d2b901
Revises: b707c467e48c
Create Date: 2027-01-01
"""
from alembic import op
import sqlalchemy as sa


revision = "c8e4a1d2b901"
down_revision = "b707c467e48c"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("users")}
    if "totp_secret" not in columns:
        op.add_column("users", sa.Column("totp_secret", sa.String(length=32), nullable=True))
    if "totp_enabled" not in columns:
        op.add_column(
            "users",
            sa.Column("totp_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        )


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("totp_enabled")
        batch_op.drop_column("totp_secret")
