"""versi notulen unik per rapat (koreksi pasca-terbit; terbit bersamaan tidak menggandakan versi)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-03 10:00:00
"""
from alembic import op


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Gagal bila sudah ada versi ganda: periksa dulu dengan
    #   SELECT meeting_id, version, COUNT(*) FROM minutes GROUP BY 1, 2 HAVING COUNT(*) > 1;
    with op.batch_alter_table('minutes') as batch_op:
        batch_op.create_unique_constraint('uq_minutes_meeting_version', ['meeting_id', 'version'])


def downgrade() -> None:
    with op.batch_alter_table('minutes') as batch_op:
        batch_op.drop_constraint('uq_minutes_meeting_version', type_='unique')
