"""branch opens_at closes_at for slots

Revision ID: fd588f0f4dac
Revises: 41d3e949ff7a
Create Date: 2026-03-19 18:26:30.817462

"""
from alembic import op
import sqlalchemy as sa


revision = "fd588f0f4dac"
down_revision = "41d3e949ff7a"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("branches", schema=None) as batch_op:
        batch_op.add_column(sa.Column("opens_at", sa.Time(), nullable=True))
        batch_op.add_column(sa.Column("closes_at", sa.Time(), nullable=True))


def downgrade():
    with op.batch_alter_table("branches", schema=None) as batch_op:
        batch_op.drop_column("closes_at")
        batch_op.drop_column("opens_at")
