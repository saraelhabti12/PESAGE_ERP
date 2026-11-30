"""add_supplier_credit_notes_and_type

Revision ID: d26a7c24a628
Revises: 'd2e3f4a5b6c7'
Create Date: 2026-10-21 11:30:21.865777

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd26a7c24a628'
down_revision: Union[str, None] = 'd2e3f4a5b6c7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add credit_note_type column (default to CUSTOMER for all existing records)
    op.add_column(
        'credit_notes',
        sa.Column(
            'credit_note_type',
            sa.String(length=50),
            server_default='CUSTOMER',
            nullable=False,
        ),
    )
    op.create_index(
        op.f('ix_credit_notes_credit_note_type'),
        'credit_notes',
        ['credit_note_type'],
        unique=False,
    )

    # 2. Add supplier_id column for supplier credit notes
    op.add_column(
        'credit_notes',
        sa.Column('supplier_id', sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        'fk_credit_notes_supplier_id',
        'credit_notes',
        'business_partners',
        ['supplier_id'],
        ['id'],
    )
    op.create_index(
        op.f('ix_credit_notes_supplier_id'),
        'credit_notes',
        ['supplier_id'],
        unique=False,
    )

    # 3. Make customer_id nullable so supplier credit notes don't require customer_id
    op.alter_column(
        'credit_notes',
        'customer_id',
        existing_type=sa.Integer(),
        nullable=True,
    )


def downgrade() -> None:
    # 1. Revert customer_id to not null (caution if supplier records exist)
    op.alter_column(
        'credit_notes',
        'customer_id',
        existing_type=sa.Integer(),
        nullable=False,
    )

    # 2. Drop supplier_id
    op.drop_index(op.f('ix_credit_notes_supplier_id'), table_name='credit_notes')
    op.drop_constraint('fk_credit_notes_supplier_id', 'credit_notes', type_='foreignkey')
    op.drop_column('credit_notes', 'supplier_id')

    # 3. Drop credit_note_type
    op.drop_index(op.f('ix_credit_notes_credit_note_type'), table_name='credit_notes')
    op.drop_column('credit_notes', 'credit_note_type')

