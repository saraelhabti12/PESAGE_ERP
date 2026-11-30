"""fleet_maintenance_full_implementation

Revision ID: a1b2c3d4e5f6
Revises: 0be49449e056
Create Date: 2026-10-15 19:32:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '0be49449e056'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add new columns to vehicles table
    op.add_column('vehicles', sa.Column('date_in_service', sa.DateTime(timezone=True), nullable=True))
    op.add_column('vehicles', sa.Column('engine_capacity', sa.String(length=50), nullable=True))
    op.add_column('vehicles', sa.Column('last_odometer_date', sa.DateTime(timezone=True), nullable=True))
    op.add_column('vehicles', sa.Column('insurance_reference', sa.String(length=100), nullable=True))

    # 2. Create odometer_readings table
    op.create_table(
        'odometer_readings',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('vehicle_id', sa.Integer(), nullable=False),
        sa.Column('reading_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('odometer_km', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('source', sa.Enum(
            'MANUAL', 'MAINTENANCE', 'FUEL', 'CORRECTION',
            name='odometer_source_enum', native_enum=False
        ), nullable=False),
        sa.Column('is_correction', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('correction_reason', sa.Text(), nullable=True),
        sa.Column('reference_id', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('recorded_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['recorded_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_odometer_readings_vehicle_id', 'odometer_readings', ['vehicle_id'], unique=False)
    op.create_index('ix_odometer_readings_reading_date', 'odometer_readings', ['reading_date'], unique=False)

    # 3. Create vehicle_maintenance_catalog table
    op.create_table(
        'vehicle_maintenance_catalog',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('label', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(length=100), nullable=True),
        sa.Column('default_interval_km', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('default_interval_months', sa.Integer(), nullable=True),
        sa.Column('default_alert_km', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('default_alert_days', sa.Integer(), nullable=True),
        sa.Column('applicable_vehicle_types', sa.Text(), nullable=True),
        sa.Column('checklist', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code', name='uq_vm_catalog_code'),
    )
    op.create_index('ix_vehicle_maintenance_catalog_code', 'vehicle_maintenance_catalog', ['code'], unique=True)

    # 4. Create vehicle_maintenance_plans table
    op.create_table(
        'vehicle_maintenance_plans',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('vehicle_id', sa.Integer(), nullable=False),
        sa.Column('catalog_id', sa.Integer(), nullable=False),
        sa.Column('interval_km', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('interval_months', sa.Integer(), nullable=True),
        sa.Column('alert_km', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('alert_days', sa.Integer(), nullable=True),
        sa.Column('last_service_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_service_odometer', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('next_due_date_override', sa.DateTime(timezone=True), nullable=True),
        sa.Column('next_due_odometer_override', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['catalog_id'], ['vehicle_maintenance_catalog.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('vehicle_id', 'catalog_id', name='uq_vehicle_catalog_plan'),
    )
    op.create_index('ix_vehicle_maintenance_plans_vehicle_id', 'vehicle_maintenance_plans', ['vehicle_id'], unique=False)
    op.create_index('ix_vehicle_maintenance_plans_catalog_id', 'vehicle_maintenance_plans', ['catalog_id'], unique=False)

    # 5. Create vehicle_maintenance_operations table
    op.create_table(
        'vehicle_maintenance_operations',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('vehicle_id', sa.Integer(), nullable=False),
        sa.Column('catalog_id', sa.Integer(), nullable=True),
        sa.Column('plan_id', sa.Integer(), nullable=True),
        sa.Column('operation_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('odometer_km', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('status', sa.Enum(
            'PLANNED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED',
            name='operation_status_enum', native_enum=False
        ), nullable=False),
        sa.Column('operation_label', sa.String(length=255), nullable=False),
        sa.Column('work_order_ref', sa.String(length=100), nullable=True),
        sa.Column('problem_description', sa.Text(), nullable=True),
        sa.Column('diagnosis', sa.Text(), nullable=True),
        sa.Column('work_performed', sa.Text(), nullable=True),
        sa.Column('garage_name', sa.String(length=255), nullable=True),
        sa.Column('technician_name', sa.String(length=255), nullable=True),
        sa.Column('invoice_reference', sa.String(length=100), nullable=True),
        sa.Column('labor_cost', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0'),
        sa.Column('parts_cost', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0'),
        sa.Column('other_cost', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0'),
        sa.Column('total_cost', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0'),
        sa.Column('next_due_odometer', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('next_due_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('labor_cost >= 0', name='chk_vmop_labor_cost_positive'),
        sa.CheckConstraint('parts_cost >= 0', name='chk_vmop_parts_cost_positive'),
        sa.CheckConstraint('other_cost >= 0', name='chk_vmop_other_cost_positive'),
        sa.CheckConstraint('total_cost >= 0', name='chk_vmop_total_cost_positive'),
        sa.CheckConstraint('odometer_km >= 0', name='chk_vmop_odometer_positive'),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['catalog_id'], ['vehicle_maintenance_catalog.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['plan_id'], ['vehicle_maintenance_plans.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_vehicle_maintenance_operations_vehicle_id', 'vehicle_maintenance_operations', ['vehicle_id'], unique=False)
    op.create_index('ix_vehicle_maintenance_operations_catalog_id', 'vehicle_maintenance_operations', ['catalog_id'], unique=False)
    op.create_index('ix_vehicle_maintenance_operations_operation_date', 'vehicle_maintenance_operations', ['operation_date'], unique=False)
    op.create_index('ix_vehicle_maintenance_operations_status', 'vehicle_maintenance_operations', ['status'], unique=False)

    # 6. Create vehicle_maintenance_parts table
    op.create_table(
        'vehicle_maintenance_parts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('operation_id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=True),
        sa.Column('designation', sa.String(length=255), nullable=False),
        sa.Column('reference', sa.String(length=100), nullable=True),
        sa.Column('quantity', sa.Numeric(precision=10, scale=2), nullable=False, server_default='1'),
        sa.Column('unit_price', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0'),
        sa.Column('total_price', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('quantity > 0', name='chk_vmpart_qty_positive'),
        sa.CheckConstraint('unit_price >= 0', name='chk_vmpart_price_positive'),
        sa.ForeignKeyConstraint(['operation_id'], ['vehicle_maintenance_operations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_vehicle_maintenance_parts_operation_id', 'vehicle_maintenance_parts', ['operation_id'], unique=False)
    op.create_index('ix_vehicle_maintenance_parts_product_id', 'vehicle_maintenance_parts', ['product_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_vehicle_maintenance_parts_product_id', table_name='vehicle_maintenance_parts')
    op.drop_index('ix_vehicle_maintenance_parts_operation_id', table_name='vehicle_maintenance_parts')
    op.drop_table('vehicle_maintenance_parts')

    op.drop_index('ix_vehicle_maintenance_operations_status', table_name='vehicle_maintenance_operations')
    op.drop_index('ix_vehicle_maintenance_operations_operation_date', table_name='vehicle_maintenance_operations')
    op.drop_index('ix_vehicle_maintenance_operations_catalog_id', table_name='vehicle_maintenance_operations')
    op.drop_index('ix_vehicle_maintenance_operations_vehicle_id', table_name='vehicle_maintenance_operations')
    op.drop_table('vehicle_maintenance_operations')

    op.drop_index('ix_vehicle_maintenance_plans_catalog_id', table_name='vehicle_maintenance_plans')
    op.drop_index('ix_vehicle_maintenance_plans_vehicle_id', table_name='vehicle_maintenance_plans')
    op.drop_table('vehicle_maintenance_plans')

    op.drop_index('ix_vehicle_maintenance_catalog_code', table_name='vehicle_maintenance_catalog')
    op.drop_table('vehicle_maintenance_catalog')

    op.drop_index('ix_odometer_readings_reading_date', table_name='odometer_readings')
    op.drop_index('ix_odometer_readings_vehicle_id', table_name='odometer_readings')
    op.drop_table('odometer_readings')

    op.drop_column('vehicles', 'insurance_reference')
    op.drop_column('vehicles', 'last_odometer_date')
    op.drop_column('vehicles', 'engine_capacity')
    op.drop_column('vehicles', 'date_in_service')
