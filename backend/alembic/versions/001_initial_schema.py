"""001_initial_schema

Initial migration creating the 18 normalized tables for JalSetu PAI Theme 4 governance platform.

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-11-29 18:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. gram_panchayats
    op.create_table(
        'gram_panchayats',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('lgd_code', sa.String(length=20), nullable=True),
        sa.Column('block_name', sa.String(length=100), nullable=False),
        sa.Column('district_name', sa.String(length=100), nullable=False),
        sa.Column('state_name', sa.String(length=100), nullable=False),
        sa.Column('pincode', sa.String(length=10), nullable=False),
        sa.Column('total_population', sa.Integer(), nullable=True),
        sa.Column('total_households', sa.Integer(), nullable=True),
        sa.Column('total_wards', sa.Integer(), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )

    # 2. users
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=True),
        sa.Column('username', sa.String(length=60), nullable=False),
        sa.Column('email', sa.String(length=120), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('role', sa.String(length=30), nullable=False),
        sa.Column('ward_no', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True, default=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
        sa.UniqueConstraint('username')
    )

    # 3. water_sources
    op.create_table(
        'water_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('source_code', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=150), nullable=False),
        sa.Column('source_type', sa.String(length=50), nullable=False),
        sa.Column('ward_no', sa.Integer(), nullable=False),
        sa.Column('capacity_litres', sa.Float(), nullable=True),
        sa.Column('is_functional', sa.Boolean(), nullable=True, default=True),
        sa.Column('latitude', sa.Float(), nullable=False),
        sa.Column('longitude', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('source_code')
    )

    # 4. water_bodies
    op.create_table(
        'water_bodies',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('body_code', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=150), nullable=False),
        sa.Column('body_type', sa.String(length=50), nullable=False),
        sa.Column('area_hectares', sa.Float(), nullable=True),
        sa.Column('storage_capacity_mcft', sa.Float(), nullable=True),
        sa.Column('is_desilted', sa.Boolean(), nullable=True, default=True),
        sa.Column('last_desilted_date', sa.Date(), nullable=True),
        sa.Column('needs_repair', sa.Boolean(), nullable=True, default=False),
        sa.Column('latitude', sa.Float(), nullable=False),
        sa.Column('longitude', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('body_code')
    )

    # 5. households
    op.create_table(
        'households',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('water_source_id', sa.Integer(), nullable=True),
        sa.Column('house_id', sa.String(length=50), nullable=False),
        sa.Column('resident_name', sa.String(length=120), nullable=False),
        sa.Column('ward_no', sa.Integer(), nullable=False),
        sa.Column('has_tap_connection', sa.Boolean(), nullable=True, default=True),
        sa.Column('tap_functional', sa.Boolean(), nullable=True, default=True),
        sa.Column('daily_supply_hours', sa.Float(), nullable=True, default=2.5),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.ForeignKeyConstraint(['water_source_id'], ['water_sources.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('house_id')
    )

    # 6. indicators
    op.create_table(
        'indicators',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=30), nullable=False),
        sa.Column('number', sa.Integer(), nullable=False),
        sa.Column('name_en', sa.String(length=200), nullable=False),
        sa.Column('name_ta', sa.String(length=255), nullable=False),
        sa.Column('name_hi', sa.String(length=255), nullable=False),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('indicator_type', sa.String(length=20), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=True, default='%'),
        sa.Column('target_value', sa.Float(), nullable=True, default=100.0),
        sa.Column('default_weight', sa.Float(), nullable=True, default=10.0),
        sa.Column('current_weight', sa.Float(), nullable=True, default=10.0),
        sa.Column('benchmark_description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code')
    )

    # 7. indicator_data_points
    op.create_table(
        'indicator_data_points',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('indicator_id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('recorded_by_id', sa.Integer(), nullable=True),
        sa.Column('period_year', sa.Integer(), nullable=True, default=2024),
        sa.Column('period_month', sa.Integer(), nullable=True, default=11),
        sa.Column('numerator_value', sa.Float(), nullable=True),
        sa.Column('denominator_value', sa.Float(), nullable=True),
        sa.Column('boolean_value', sa.Boolean(), nullable=True),
        sa.Column('calculated_percentage', sa.Float(), nullable=True, default=0.0),
        sa.Column('weighted_score', sa.Float(), nullable=True, default=0.0),
        sa.Column('status', sa.String(length=30), nullable=True, default='needs_improvement'),
        sa.Column('remarks', sa.Text(), nullable=True),
        sa.Column('recorded_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.ForeignKeyConstraint(['indicator_id'], ['indicators.id']),
        sa.ForeignKeyConstraint(['recorded_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 8. indicator_status_log
    op.create_table(
        'indicator_status_log',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('indicator_id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('changed_by_id', sa.Integer(), nullable=True),
        sa.Column('old_status', sa.String(length=30), nullable=True),
        sa.Column('new_status', sa.String(length=30), nullable=False),
        sa.Column('old_score', sa.Float(), nullable=True),
        sa.Column('new_score', sa.Float(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['changed_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.ForeignKeyConstraint(['indicator_id'], ['indicators.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 9. tasks
    op.create_table(
        'tasks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('indicator_id', sa.Integer(), nullable=True),
        sa.Column('assigned_to_id', sa.Integer(), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('due_date', sa.Date(), nullable=True),
        sa.Column('priority', sa.String(length=20), nullable=True, default='medium'),
        sa.Column('status', sa.String(length=30), nullable=True, default='pending'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['assigned_to_id'], ['users.id']),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.ForeignKeyConstraint(['indicator_id'], ['indicators.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 10. evidence
    op.create_table(
        'evidence',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('indicator_id', sa.Integer(), nullable=True),
        sa.Column('task_id', sa.Integer(), nullable=True),
        sa.Column('uploaded_by_id', sa.Integer(), nullable=False),
        sa.Column('verified_by_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=150), nullable=False),
        sa.Column('evidence_type', sa.String(length=50), nullable=False),
        sa.Column('file_url', sa.String(length=255), nullable=False),
        sa.Column('file_size_kb', sa.Integer(), nullable=True, default=512),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('verified_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.ForeignKeyConstraint(['indicator_id'], ['indicators.id']),
        sa.ForeignKeyConstraint(['task_id'], ['tasks.id']),
        sa.ForeignKeyConstraint(['uploaded_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['verified_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 11. bills
    op.create_table(
        'bills',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('task_id', sa.Integer(), nullable=True),
        sa.Column('approved_by_id', sa.Integer(), nullable=True),
        sa.Column('bill_number', sa.String(length=60), nullable=False),
        sa.Column('vendor_name', sa.String(length=150), nullable=False),
        sa.Column('scheme_name', sa.String(length=50), nullable=False),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('bill_date', sa.Date(), nullable=False),
        sa.Column('is_approved', sa.Boolean(), nullable=True, default=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['approved_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.ForeignKeyConstraint(['task_id'], ['tasks.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('bill_number')
    )

    # 12. payments
    op.create_table(
        'payments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('bill_id', sa.Integer(), nullable=False),
        sa.Column('payment_reference', sa.String(length=100), nullable=False),
        sa.Column('payment_mode', sa.String(length=40), nullable=True, default='pfms'),
        sa.Column('amount_paid', sa.Float(), nullable=False),
        sa.Column('payment_date', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=True, default='processed'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['bill_id'], ['bills.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('payment_reference')
    )

    # 13. meetings
    op.create_table(
        'meetings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('chairperson_id', sa.Integer(), nullable=True),
        sa.Column('meeting_type', sa.String(length=40), nullable=False),
        sa.Column('meeting_date', sa.DateTime(), nullable=False),
        sa.Column('location', sa.String(length=150), nullable=False),
        sa.Column('total_attendees', sa.Integer(), nullable=True, default=0),
        sa.Column('women_attendees', sa.Integer(), nullable=True, default=0),
        sa.Column('minutes_text', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['chairperson_id'], ['users.id']),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 14. meeting_decisions
    op.create_table(
        'meeting_decisions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('meeting_id', sa.Integer(), nullable=False),
        sa.Column('indicator_id', sa.Integer(), nullable=True),
        sa.Column('resolution_number', sa.String(length=60), nullable=False),
        sa.Column('agenda_topic', sa.String(length=200), nullable=False),
        sa.Column('decision_summary', sa.Text(), nullable=False),
        sa.Column('is_implemented', sa.Boolean(), nullable=True, default=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['indicator_id'], ['indicators.id']),
        sa.ForeignKeyConstraint(['meeting_id'], ['meetings.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 15. complaints
    op.create_table(
        'complaints',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('gp_id', sa.Integer(), nullable=False),
        sa.Column('household_id', sa.Integer(), nullable=True),
        sa.Column('assigned_worker_id', sa.Integer(), nullable=True),
        sa.Column('ticket_no', sa.String(length=50), nullable=False),
        sa.Column('house_id_str', sa.String(length=50), nullable=False),
        sa.Column('ward_no', sa.Integer(), nullable=False),
        sa.Column('citizen_phone', sa.String(length=20), nullable=False),
        sa.Column('complaint_type', sa.String(length=50), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('audio_recording_url', sa.String(length=255), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=True, default='pending'),
        sa.Column('resolution_notes', sa.Text(), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('resolved_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['assigned_worker_id'], ['users.id']),
        sa.ForeignKeyConstraint(['gp_id'], ['gram_panchayats.id']),
        sa.ForeignKeyConstraint(['household_id'], ['households.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('ticket_no')
    )

    # 16. ftk_tests
    op.create_table(
        'ftk_tests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('source_id', sa.Integer(), nullable=False),
        sa.Column('tested_by_id', sa.Integer(), nullable=False),
        sa.Column('test_date', sa.DateTime(), nullable=True),
        sa.Column('ph', sa.Float(), nullable=True, default=7.2),
        sa.Column('turbidity_ntu', sa.Float(), nullable=True, default=2.0),
        sa.Column('residual_chlorine_ppm', sa.Float(), nullable=True, default=0.2),
        sa.Column('total_dissolved_solids_ppm', sa.Float(), nullable=True, default=380.0),
        sa.Column('coliform_bacteria', sa.Boolean(), nullable=True, default=False),
        sa.Column('chemical_status', sa.String(length=30), nullable=True, default='safe'),
        sa.Column('overall_safe', sa.Boolean(), nullable=True, default=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['source_id'], ['water_sources.id']),
        sa.ForeignKeyConstraint(['tested_by_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 17. supply_checks
    op.create_table(
        'supply_checks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('source_id', sa.Integer(), nullable=False),
        sa.Column('checked_by_id', sa.Integer(), nullable=False),
        sa.Column('check_date', sa.Date(), nullable=False),
        sa.Column('ward_no', sa.Integer(), nullable=False),
        sa.Column('supply_start_time', sa.Time(), nullable=True),
        sa.Column('supply_end_time', sa.Time(), nullable=True),
        sa.Column('hours_supplied', sa.Float(), nullable=True, default=2.5),
        sa.Column('pressure_status', sa.String(length=30), nullable=True, default='adequate'),
        sa.Column('remarks', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['checked_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['source_id'], ['water_sources.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 18. audit_log
    op.create_table(
        'audit_log',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('action', sa.String(length=50), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False),
        sa.Column('entity_id', sa.String(length=100), nullable=False),
        sa.Column('user_role', sa.String(length=40), nullable=True, default='anonymous'),
        sa.Column('old_values', sa.JSON(), nullable=True),
        sa.Column('new_values', sa.JSON(), nullable=True),
        sa.Column('ip_address', sa.String(length=50), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

def downgrade() -> None:
    op.drop_table('audit_log')
    op.drop_table('supply_checks')
    op.drop_table('ftk_tests')
    op.drop_table('complaints')
    op.drop_table('meeting_decisions')
    op.drop_table('meetings')
    op.drop_table('payments')
    op.drop_table('bills')
    op.drop_table('evidence')
    op.drop_table('tasks')
    op.drop_table('indicator_status_log')
    op.drop_table('indicator_data_points')
    op.drop_table('indicators')
    op.drop_table('households')
    op.drop_table('water_bodies')
    op.drop_table('water_sources')
    op.drop_table('users')
    op.drop_table('gram_panchayats')
