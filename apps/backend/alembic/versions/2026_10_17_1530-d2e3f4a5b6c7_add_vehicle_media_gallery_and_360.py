"""add vehicle_media table for gallery, video, and 360 degree sequences

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
Create Date: 2026-10-17 15:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd2e3f4a5b6c7'
down_revision: Union[str, None] = 'c1d2e3f4a5b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'vehicle_media',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('vehicle_id', sa.Integer(), nullable=False),
        sa.Column(
            'media_type',
            sa.Enum('PHOTO', 'VIDEO', name='vehicle_media_type_enum', native_enum=False),
            server_default='PHOTO',
            nullable=False
        ),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('stored_filename', sa.String(length=255), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('file_type', sa.String(length=100), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=True),
        sa.Column('caption', sa.Text(), nullable=True),
        sa.Column('is_360', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('sequence_order', sa.Integer(), server_default='0', nullable=False),
        sa.Column('uploaded_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_vehicle_media_vehicle_id'), 'vehicle_media', ['vehicle_id'], unique=False)
    op.create_index(op.f('ix_vehicle_media_media_type'), 'vehicle_media', ['media_type'], unique=False)
    op.create_index(op.f('ix_vehicle_media_is_360'), 'vehicle_media', ['is_360'], unique=False)
    op.create_index(op.f('ix_vehicle_media_uploaded_by'), 'vehicle_media', ['uploaded_by'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_vehicle_media_uploaded_by'), table_name='vehicle_media')
    op.drop_index(op.f('ix_vehicle_media_is_360'), table_name='vehicle_media')
    op.drop_index(op.f('ix_vehicle_media_media_type'), table_name='vehicle_media')
    op.drop_index(op.f('ix_vehicle_media_vehicle_id'), table_name='vehicle_media')
    op.drop_table('vehicle_media')
