"""lease job: job running milik worker yang mati diambil ulang otomatis (T-z603)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-03 12:00:00
"""
import sqlalchemy as sa
from alembic import op


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Job running dari versi lama (lease_until NULL) dianggap yatim dan diambil ulang: upgrade membuat ulang container worker.
    with op.batch_alter_table('jobs') as batch_op:
        batch_op.add_column(sa.Column('lease_until', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('claim_token', sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('jobs') as batch_op:
        batch_op.drop_column('claim_token')
        batch_op.drop_column('lease_until')
