"""add unit and notes to vehicle_maintenance_parts

Revision ID: c1d2e3f4a5b6
Revises: a1b2c3d4e5f6
Create Date: 2026-10-16 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c1d2e3f4a5b6'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('vehicle_maintenance_parts', sa.Column('unit', sa.String(length=50), nullable=True))
    op.add_column('vehicle_maintenance_parts', sa.Column('notes', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('vehicle_maintenance_parts', 'notes')
    op.drop_column('vehicle_maintenance_parts', 'unit')
