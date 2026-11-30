"""add_sav_ipfna_ipfa_workflow

Revision ID: e3f4a5b6c7d8
Revises: 'd26a7c24a628'
Create Date: 2026-10-27 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e3f4a5b6c7d8'
down_revision: Union[str, None] = 'd26a7c24a628'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create maintenance_contracts table
    op.create_table(
        'maintenance_contracts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('contract_number', sa.String(length=50), nullable=False),
        sa.Column('customer_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('contract_type', sa.String(length=50), server_default='PREVENTIVE_ONLY', nullable=False),
        sa.Column('status', sa.String(length=50), server_default='ACTIVE', nullable=False),
        sa.Column('start_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('periodicity_months', sa.Integer(), server_default='6', nullable=False),
        sa.Column('included_visits', sa.Integer(), server_default='2', nullable=False),
        sa.Column('completed_visits', sa.Integer(), server_default='0', nullable=False),
        sa.Column('amount_ht', sa.Numeric(precision=12, scale=2), server_default='0.00', nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['customer_id'], ['business_partners.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_maintenance_contracts_contract_number'), 'maintenance_contracts', ['contract_number'], unique=True)
    op.create_index(op.f('ix_maintenance_contracts_customer_id'), 'maintenance_contracts', ['customer_id'], unique=False)
    op.create_index(op.f('ix_maintenance_contracts_status'), 'maintenance_contracts', ['status'], unique=False)

    # 2. Create contract_equipments association table
    op.create_table(
        'contract_equipments',
        sa.Column('contract_id', sa.Integer(), nullable=False),
        sa.Column('equipment_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['contract_id'], ['maintenance_contracts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('contract_id', 'equipment_id')
    )

    # 3. Create intervention_requests table
    op.create_table(
        'intervention_requests',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('request_number', sa.String(length=50), nullable=False),
        sa.Column('customer_id', sa.Integer(), nullable=False),
        sa.Column('equipment_id', sa.Integer(), nullable=True),
        sa.Column('request_date', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('contact_name', sa.String(length=150), nullable=True),
        sa.Column('contact_phone', sa.String(length=50), nullable=True),
        sa.Column('contact_email', sa.String(length=100), nullable=True),
        sa.Column('site_location', sa.String(length=255), nullable=True),
        sa.Column('request_origin', sa.String(length=50), server_default='CUSTOMER_CLAIM', nullable=False),
        sa.Column('intervention_type', sa.String(length=50), server_default='CORRECTIVE_MAINTENANCE', nullable=False),
        sa.Column('urgency_level', sa.String(length=50), server_default='NORMAL', nullable=False),
        sa.Column('client_symptom', sa.Text(), nullable=False),
        sa.Column('problem_details', sa.Text(), nullable=True),
        sa.Column('commercial_coverage', sa.String(length=50), server_default='PENDING_REVIEW', nullable=False),
        sa.Column('quote_id', sa.Integer(), nullable=True),
        sa.Column('customer_po_number', sa.String(length=100), nullable=True),
        sa.Column('authorization_reference', sa.String(length=100), nullable=True),
        sa.Column('is_authorized', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('status', sa.String(length=50), server_default='RECEIVED', nullable=False),
        sa.Column('internal_comments', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['customer_id'], ['business_partners.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['equipment_id'], ['equipments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['quote_id'], ['quotes.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_intervention_requests_request_number'), 'intervention_requests', ['request_number'], unique=True)
    op.create_index(op.f('ix_intervention_requests_customer_id'), 'intervention_requests', ['customer_id'], unique=False)
    op.create_index(op.f('ix_intervention_requests_equipment_id'), 'intervention_requests', ['equipment_id'], unique=False)
    op.create_index(op.f('ix_intervention_requests_status'), 'intervention_requests', ['status'], unique=False)

    # 4. Enrich equipments table
    op.add_column('equipments', sa.Column('instrument_category', sa.String(length=20), server_default='IPFNA', nullable=False))
    op.add_column('equipments', sa.Column('accuracy_class', sa.String(length=50), server_default='CLASSE_III', nullable=True))
    op.add_column('equipments', sa.Column('scale_interval_e', sa.Numeric(precision=10, scale=3), nullable=True))
    op.add_column('equipments', sa.Column('scale_interval_d', sa.Numeric(precision=10, scale=3), nullable=True))
    op.add_column('equipments', sa.Column('num_scale_intervals_n', sa.Integer(), nullable=True))
    op.add_column('equipments', sa.Column('client_asset_number', sa.String(length=100), nullable=True))
    op.add_column('equipments', sa.Column('model_approval_number', sa.String(length=100), nullable=True))
    op.add_column('equipments', sa.Column('sealing_notes', sa.Text(), nullable=True))
    op.add_column('equipments', sa.Column('verification_sticker', sa.String(length=50), nullable=True))
    op.add_column('equipments', sa.Column('last_verification_date', sa.DateTime(timezone=True), nullable=True))
    op.add_column('equipments', sa.Column('next_verification_date', sa.DateTime(timezone=True), nullable=True))
    op.add_column('equipments', sa.Column('warranty_end_date', sa.DateTime(timezone=True), nullable=True))
    op.add_column('equipments', sa.Column('has_active_contract', sa.Boolean(), server_default='false', nullable=False))
    op.create_index(op.f('ix_equipments_instrument_category'), 'equipments', ['instrument_category'], unique=False)

    # 5. Enrich interventions table
    op.add_column('interventions', sa.Column('request_id', sa.Integer(), nullable=True))
    op.add_column('interventions', sa.Column('work_order_code', sa.String(length=50), nullable=True))
    op.add_column('interventions', sa.Column('vehicle_id', sa.Integer(), nullable=True))
    op.add_column('interventions', sa.Column('scheduled_start', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('scheduled_end', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('actual_departure_time', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('actual_arrival_time', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('actual_completion_time', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('travel_hours', sa.Numeric(precision=5, scale=2), server_default='0.00', nullable=False))
    op.add_column('interventions', sa.Column('work_hours', sa.Numeric(precision=5, scale=2), server_default='0.00', nullable=False))

    op.add_column('interventions', sa.Column('administrative_status', sa.String(length=50), server_default='DRAFT', nullable=False))
    op.add_column('interventions', sa.Column('execution_status', sa.String(length=50), server_default='UNSCHEDULED', nullable=False))
    op.add_column('interventions', sa.Column('technical_result', sa.String(length=50), server_default='PENDING', nullable=False))
    op.add_column('interventions', sa.Column('report_status', sa.String(length=50), server_default='DRAFT', nullable=False))
    op.add_column('interventions', sa.Column('financial_status', sa.String(length=50), server_default='PENDING', nullable=False))

    op.add_column('interventions', sa.Column('initial_visual_condition', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('initial_sealings_condition', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('initial_zero_condition', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('controls_performed', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('root_cause_identified', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('unverified_hypotheses', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('adjustments_made', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('tools_and_standards_used', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('metrological_test_conditions', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('standard_weights_details', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('metrological_tests_data', sa.JSON(), nullable=True))
    op.add_column('interventions', sa.Column('metrological_conformity', sa.String(length=50), server_default='NON_APPLICABLE', nullable=False))

    op.add_column('interventions', sa.Column('commissioning_decision', sa.String(length=50), server_default='PENDING', nullable=False))
    op.add_column('interventions', sa.Column('commissioning_notes', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('next_steps', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('subsequent_actions_required', sa.Text(), nullable=True))

    op.add_column('interventions', sa.Column('technician_signature', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('validated_by_id', sa.Integer(), nullable=True))
    op.add_column('interventions', sa.Column('validated_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('validation_notes', sa.Text(), nullable=True))

    op.add_column('interventions', sa.Column('client_signatory_name', sa.String(length=150), nullable=True))
    op.add_column('interventions', sa.Column('client_signed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('client_signature_data', sa.Text(), nullable=True))

    op.add_column('interventions', sa.Column('closed_by_id', sa.Integer(), nullable=True))
    op.add_column('interventions', sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('interventions', sa.Column('closure_notes', sa.Text(), nullable=True))
    op.add_column('interventions', sa.Column('is_locked', sa.Boolean(), server_default='false', nullable=False))

    op.create_foreign_key('fk_interventions_request_id', 'interventions', 'intervention_requests', ['request_id'], ['id'], ondelete='SET NULL')
    op.create_foreign_key('fk_interventions_vehicle_id', 'interventions', 'vehicles', ['vehicle_id'], ['id'], ondelete='SET NULL')
    op.create_foreign_key('fk_interventions_validated_by_id', 'interventions', 'users', ['validated_by_id'], ['id'], ondelete='SET NULL')
    op.create_foreign_key('fk_interventions_closed_by_id', 'interventions', 'users', ['closed_by_id'], ['id'], ondelete='SET NULL')

    op.create_index(op.f('ix_interventions_work_order_code'), 'interventions', ['work_order_code'], unique=True)
    op.create_index(op.f('ix_interventions_request_id'), 'interventions', ['request_id'], unique=False)
    op.create_index(op.f('ix_interventions_vehicle_id'), 'interventions', ['vehicle_id'], unique=False)
    op.create_index(op.f('ix_interventions_administrative_status'), 'interventions', ['administrative_status'], unique=False)
    op.create_index(op.f('ix_interventions_execution_status'), 'interventions', ['execution_status'], unique=False)
    op.create_index(op.f('ix_interventions_technical_result'), 'interventions', ['technical_result'], unique=False)
    op.create_index(op.f('ix_interventions_report_status'), 'interventions', ['report_status'], unique=False)
    op.create_index(op.f('ix_interventions_financial_status'), 'interventions', ['financial_status'], unique=False)


def downgrade() -> None:
    pass
