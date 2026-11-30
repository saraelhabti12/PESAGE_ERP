"""add_planning_events_and_rules

Revision ID: f4a5b6c7d8e9
Revises: e3f4a5b6c7d8
Create Date: 2026-11-10 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f4a5b6c7d8e9'
down_revision: Union[str, None] = 'e3f4a5b6c7d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create planning_rules table
    op.create_table(
        'planning_rules',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('rule_code', sa.String(length=100), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('label', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_enabled', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('lead_days', sa.Integer(), server_default='0', nullable=False),
        sa.Column('default_reminder_minutes', sa.Integer(), server_default='60', nullable=False),
        sa.Column('default_priority', sa.String(length=50), server_default='NORMAL', nullable=False),
        sa.Column('auto_complete_on_source_closure', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_planning_rules_rule_code'), 'planning_rules', ['rule_code'], unique=True)
    op.create_index(op.f('ix_planning_rules_category'), 'planning_rules', ['category'], unique=False)

    # 2. Create planning_events table
    op.create_table(
        'planning_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('priority', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('start_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_all_day', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('is_automatic', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('source_type', sa.String(length=50), nullable=True),
        sa.Column('source_id', sa.Integer(), nullable=True),
        sa.Column('source_ref', sa.String(length=100), nullable=True),
        sa.Column('event_rule_code', sa.String(length=100), nullable=True),
        sa.Column('reminder_minutes', sa.Integer(), nullable=True),
        sa.Column('reminder_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_reminder_sent', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('notification_id', sa.Integer(), nullable=True),
        sa.Column('assigned_to_id', sa.Integer(), nullable=True),
        sa.Column('assigned_employee_id', sa.Integer(), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['assigned_to_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['assigned_employee_id'], ['employees.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['notification_id'], ['notifications.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_planning_events_category'), 'planning_events', ['category'], unique=False)
    op.create_index(op.f('ix_planning_events_priority'), 'planning_events', ['priority'], unique=False)
    op.create_index(op.f('ix_planning_events_status'), 'planning_events', ['status'], unique=False)
    op.create_index(op.f('ix_planning_events_start_date'), 'planning_events', ['start_date'], unique=False)
    op.create_index(op.f('ix_planning_events_is_automatic'), 'planning_events', ['is_automatic'], unique=False)
    op.create_index(op.f('ix_planning_events_source_type'), 'planning_events', ['source_type'], unique=False)
    op.create_index(op.f('ix_planning_events_source_id'), 'planning_events', ['source_id'], unique=False)
    op.create_index(op.f('ix_planning_events_event_rule_code'), 'planning_events', ['event_rule_code'], unique=False)
    op.create_index(op.f('ix_planning_events_reminder_at'), 'planning_events', ['reminder_at'], unique=False)
    op.create_index('idx_planning_source_lookup', 'planning_events', ['source_type', 'source_id', 'event_rule_code'], unique=False)
    op.create_index('idx_planning_dates_status', 'planning_events', ['start_date', 'status'], unique=False)


def downgrade() -> None:
    op.drop_index('idx_planning_dates_status', table_name='planning_events')
    op.drop_index('idx_planning_source_lookup', table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_reminder_at'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_event_rule_code'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_source_id'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_source_type'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_is_automatic'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_start_date'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_status'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_priority'), table_name='planning_events')
    op.drop_index(op.f('ix_planning_events_category'), table_name='planning_events')
    op.drop_table('planning_events')

    op.drop_index(op.f('ix_planning_rules_category'), table_name='planning_rules')
    op.drop_index(op.f('ix_planning_rules_rule_code'), table_name='planning_rules')
    op.drop_table('planning_rules')

