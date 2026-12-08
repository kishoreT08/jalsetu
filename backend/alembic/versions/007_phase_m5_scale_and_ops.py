"""007_phase_m5_scale_and_ops

Revision ID: 007_phase_m5_scale_and_ops
Revises: 006_phase_m4_settings_and_i18n
Create Date: 2026-12-08 09:45:00.000000

Reversible Phase M5 migration:
Adds composite gp_id indexes across high-volume tenant tables for fast multi-GP scale.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "007_phase_m5_scale_and_ops"
down_revision: Union[str, None] = "006_phase_m4_settings_and_i18n"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COMPOSITE_INDEXES = [
    ("ix_households_gp_ward", "households", ["gp_id", "ward_no"]),
    ("ix_tasks_gp_status_due", "tasks", ["gp_id", "status", "due_date"]),
    ("ix_evidence_gp_indicator", "evidence", ["gp_id", "indicator_id"]),
    ("ix_audit_gp_timestamp", "audit_log", ["gp_id", "timestamp"]),
    ("ix_hh_bills_gp_status_period", "household_water_bills", ["gp_id", "status", "billing_year", "billing_month"]),
    ("ix_ai_pending_gp_user_status", "ai_pending_actions", ["gp_id", "user_id", "status"]),
    ("ix_stored_files_gp_key", "stored_files", ["gp_id", "file_key"]),
]


def _existing_indexes(bind, table_name: str) -> set:
    insp = sa.inspect(bind)
    if table_name not in insp.get_table_names():
        return set()
    return {idx["name"] for idx in insp.get_indexes(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())
    for idx_name, table_name, cols in COMPOSITE_INDEXES:
        if table_name not in existing_tables:
            continue
        existing = _existing_indexes(bind, table_name)
        if idx_name not in existing:
            op.create_index(idx_name, table_name, cols)


def downgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())
    for idx_name, table_name, _cols in reversed(COMPOSITE_INDEXES):
        if table_name not in existing_tables:
            continue
        existing = _existing_indexes(bind, table_name)
        if idx_name in existing:
            op.drop_index(idx_name, table_name=table_name)
