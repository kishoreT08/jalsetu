"""004_phase_m2_rollups_and_roles

Revision ID: 004_phase_m2_rollups_and_roles
Revises: 003_multi_gp_foundation
Create Date: 2026-12-04 11:30:00.000000

Reversible Phase M2 migration matching backend/app/models/models.py:
1. Adds scope_level and scope_id columns + indexes on users.
2. Creates precomputed summary tables:
   - gp_theme4_summaries
   - hierarchy_rollup_summaries
   - gp_score_snapshots
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "004_phase_m2_rollups_and_roles"
down_revision: Union[str, None] = "003_multi_gp_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_tables(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _existing_cols(bind, table: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    if "users" in tables:
        cols = _existing_cols(bind, "users")
        if "scope_level" not in cols:
            op.add_column(
                "users",
                sa.Column("scope_level", sa.String(20), nullable=False, server_default="gp"),
            )
            op.create_index("ix_users_scope_level", "users", ["scope_level"])
        if "scope_id" not in cols:
            op.add_column("users", sa.Column("scope_id", sa.Integer(), nullable=True))
            op.create_index("ix_users_scope_id", "users", ["scope_id"])

        op.execute("UPDATE users SET scope_level = 'global' WHERE role IN ('admin', 'super_admin') AND scope_level = 'gp'")
        op.execute("UPDATE users SET scope_level = 'gp' WHERE scope_level IS NULL")

    if "gp_theme4_summaries" not in tables:
        op.create_table(
            "gp_theme4_summaries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("gp_id", sa.Integer(), sa.ForeignKey("gram_panchayats.id"), nullable=False, unique=True),
            sa.Column("block_id", sa.Integer(), sa.ForeignKey("blocks.id"), nullable=True),
            sa.Column("district_id", sa.Integer(), sa.ForeignKey("districts.id"), nullable=True),
            sa.Column("state_id", sa.Integer(), sa.ForeignKey("states.id"), nullable=True),
            sa.Column("lgd_code", sa.String(30), nullable=False),
            sa.Column("gp_code", sa.String(12), nullable=False),
            sa.Column("gp_name", sa.String(150), nullable=False),
            sa.Column("block_name", sa.String(100), nullable=False, server_default=""),
            sa.Column("district_name", sa.String(100), nullable=False, server_default=""),
            sa.Column("state_name", sa.String(100), nullable=False, server_default=""),
            sa.Column("gp_status", sa.String(20), nullable=False, server_default="approved"),
            sa.Column("has_data", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("indicators_reported_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("data_completeness_pct", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("composite_score", sa.Float(), nullable=True),
            sa.Column("star_rating", sa.Integer(), nullable=True),
            sa.Column("tier_label", sa.String(80), nullable=False, server_default="No data"),
            sa.Column("priority_a_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("priority_b_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("priority_c_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("missing_count", sa.Integer(), nullable=False, server_default="10"),
            sa.Column("mandatory_priority_a_flag", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("mandatory_priority_a_codes", sa.JSON(), nullable=False),
            sa.Column("indicator_statuses_json", sa.JSON(), nullable=False),
            sa.Column("last_updated_at", sa.DateTime(), nullable=True),
            sa.Column("computed_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_gp_theme4_summaries_gp_id", "gp_theme4_summaries", ["gp_id"], unique=True)
        op.create_index("ix_gp_theme4_summaries_block_id", "gp_theme4_summaries", ["block_id"])
        op.create_index("ix_gp_theme4_summaries_district_id", "gp_theme4_summaries", ["district_id"])
        op.create_index("ix_gp_theme4_summaries_state_id", "gp_theme4_summaries", ["state_id"])
        op.create_index("ix_gp_theme4_summaries_lgd_code", "gp_theme4_summaries", ["lgd_code"])
        op.create_index("ix_gp_theme4_summaries_gp_code", "gp_theme4_summaries", ["gp_code"])
        op.create_index("ix_gp_theme4_summaries_gp_status", "gp_theme4_summaries", ["gp_status"])
        op.create_index("ix_gp_theme4_summaries_has_data", "gp_theme4_summaries", ["has_data"])
        op.create_index("ix_gp_theme4_summaries_composite_score", "gp_theme4_summaries", ["composite_score"])
        op.create_index("ix_gp_theme4_summaries_mandatory_priority_a_flag", "gp_theme4_summaries", ["mandatory_priority_a_flag"])
        op.create_index("ix_gp_theme4_summaries_last_updated_at", "gp_theme4_summaries", ["last_updated_at"])

    if "hierarchy_rollup_summaries" not in tables:
        op.create_table(
            "hierarchy_rollup_summaries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("scope_level", sa.String(20), nullable=False),
            sa.Column("scope_id", sa.Integer(), nullable=False),
            sa.Column("scope_name", sa.String(150), nullable=False),
            sa.Column("parent_name", sa.String(150), nullable=True),
            sa.Column("total_gps", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("reporting_gps", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("no_data_gps", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("avg_composite_score", sa.Float(), nullable=True),
            sa.Column("avg_completeness_pct", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("total_priority_a", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("total_priority_b", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("total_priority_c", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("mandatory_a_gp_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("stale_gp_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("weakest_indicators_json", sa.JSON(), nullable=False),
            sa.Column("indicator_averages_json", sa.JSON(), nullable=False),
            sa.Column("computed_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("scope_level", "scope_id", name="uq_hierarchy_rollup_scope"),
        )
        op.create_index("ix_hierarchy_rollup_summaries_scope_level", "hierarchy_rollup_summaries", ["scope_level"])
        op.create_index("ix_hierarchy_rollup_summaries_scope_id", "hierarchy_rollup_summaries", ["scope_id"])

    if "gp_score_snapshots" not in tables:
        op.create_table(
            "gp_score_snapshots",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("gp_id", sa.Integer(), sa.ForeignKey("gram_panchayats.id"), nullable=False),
            sa.Column("block_id", sa.Integer(), nullable=True),
            sa.Column("district_id", sa.Integer(), nullable=True),
            sa.Column("state_id", sa.Integer(), nullable=True),
            sa.Column("period_label", sa.String(20), nullable=False),
            sa.Column("snapshot_date", sa.Date(), nullable=False),
            sa.Column("has_data", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("composite_score", sa.Float(), nullable=True),
            sa.Column("data_completeness_pct", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("priority_a_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("gp_id", "period_label", name="uq_gp_score_snapshot_period"),
        )
        op.create_index("ix_gp_score_snapshots_gp_id", "gp_score_snapshots", ["gp_id"])
        op.create_index("ix_gp_score_snapshots_block_id", "gp_score_snapshots", ["block_id"])
        op.create_index("ix_gp_score_snapshots_district_id", "gp_score_snapshots", ["district_id"])
        op.create_index("ix_gp_score_snapshots_state_id", "gp_score_snapshots", ["state_id"])
        op.create_index("ix_gp_score_snapshots_period_label", "gp_score_snapshots", ["period_label"])
        op.create_index("ix_gp_score_snapshots_snapshot_date", "gp_score_snapshots", ["snapshot_date"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    if "gp_score_snapshots" in tables:
        op.drop_table("gp_score_snapshots")
    if "hierarchy_rollup_summaries" in tables:
        op.drop_table("hierarchy_rollup_summaries")
    if "gp_theme4_summaries" in tables:
        op.drop_table("gp_theme4_summaries")
    if "users" in tables:
        cols = _existing_cols(bind, "users")
        existing_indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes("users")}
        if "ix_users_scope_id" in existing_indexes:
            op.drop_index("ix_users_scope_id", table_name="users")
        if "ix_users_scope_level" in existing_indexes:
            op.drop_index("ix_users_scope_level", table_name="users")
        if "scope_id" in cols:
            op.drop_column("users", "scope_id")
        if "scope_level" in cols:
            op.drop_column("users", "scope_level")
