"""003_multi_gp_foundation

Revision ID: 003_multi_gp_foundation
Revises: 002_add_meeting_decisions_pipeline
Create Date: 2026-12-04 10:00:00.000000

Reversible Phase M1 migration:
1. Creates states, districts, blocks, user_gp_access, and stored_files tables.
2. Adds block_id, gp_code, languages, status to gram_panchayats and backfills Karasangal (gp_id=1).
3. Adds legacy_house_id to households.
4. Adds indexed gp_id FK to all previously unscoped village-data tables and backfills existing rows to Karasangal (gp_id=1).
5. Enables PostgreSQL Row-Level Security policies when running against PostgreSQL.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "003_multi_gp_foundation"
down_revision: Union[str, None] = "002_add_meeting_decisions_pipeline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES_ADDING_GP_ID = [
    "payments",
    "meeting_decisions",
    "ftk_tests",
    "supply_checks",
    "audit_log",
    "household_water_payments",
    "billing_reminder_logs",
    "task_notifications",
    "ai_pending_actions",
    "ai_feedback",
]

TENANT_SCOPED_TABLES = [
    "users",
    "water_sources",
    "water_bodies",
    "households",
    "indicator_data_points",
    "indicator_status_log",
    "tasks",
    "evidence",
    "bills",
    "payments",
    "meetings",
    "meeting_decisions",
    "complaints",
    "ftk_tests",
    "supply_checks",
    "audit_log",
    "water_tariff_config",
    "household_water_bills",
    "household_water_payments",
    "billing_reminder_logs",
    "task_notifications",
    "feeder_channels",
    "blockage_reports",
    "water_quality_alerts",
    "water_testing_reminders",
    "daily_supply_verifications",
    "water_level_logs",
    "rainfall_configs",
    "assistant_notes",
    "ai_pending_actions",
    "public_buildings",
    "water_budget_approvals",
    "ai_feedback",
    "stored_files",
]


def _existing_tables(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _existing_cols(bind, table: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    if "states" not in tables:
        op.create_table(
            "states",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("lgd_code", sa.String(30), nullable=False, unique=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_states_lgd_code", "states", ["lgd_code"], unique=True)

    if "districts" not in tables:
        op.create_table(
            "districts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("state_id", sa.Integer(), sa.ForeignKey("states.id"), nullable=False),
            sa.Column("lgd_code", sa.String(30), nullable=False, unique=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_districts_state_id", "districts", ["state_id"])
        op.create_index("ix_districts_lgd_code", "districts", ["lgd_code"], unique=True)

    if "blocks" not in tables:
        op.create_table(
            "blocks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("district_id", sa.Integer(), sa.ForeignKey("districts.id"), nullable=False),
            sa.Column("lgd_code", sa.String(30), nullable=False, unique=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_blocks_district_id", "blocks", ["district_id"])
        op.create_index("ix_blocks_lgd_code", "blocks", ["lgd_code"], unique=True)

    if "gram_panchayats" in tables:
        gp_cols = _existing_cols(bind, "gram_panchayats")
        with op.batch_alter_table("gram_panchayats") as batch_op:
            if "block_id" not in gp_cols:
                batch_op.add_column(sa.Column("block_id", sa.Integer(), nullable=True))
            if "gp_code" not in gp_cols:
                batch_op.add_column(sa.Column("gp_code", sa.String(12), nullable=False, server_default="KAR"))
            if "languages" not in gp_cols:
                batch_op.add_column(sa.Column("languages", sa.JSON(), nullable=True))
            if "status" not in gp_cols:
                batch_op.add_column(sa.Column("status", sa.String(20), nullable=False, server_default="approved"))

        # Seed pilot hierarchy and link Karasangal GP (id=1) cleanly
        bind.execute(sa.text(
            "INSERT INTO states (id, lgd_code, name, status) "
            "SELECT 1, '33', 'Tamil Nadu', 'active' "
            "WHERE NOT EXISTS (SELECT 1 FROM states WHERE lgd_code = '33')"
        ))
        bind.execute(sa.text(
            "INSERT INTO districts (id, state_id, lgd_code, name, status) "
            "SELECT 1, 1, '578', 'Kancheepuram', 'active' "
            "WHERE NOT EXISTS (SELECT 1 FROM districts WHERE lgd_code = '578')"
        ))
        bind.execute(sa.text(
            "INSERT INTO blocks (id, district_id, lgd_code, name, status) "
            "SELECT 1, 1, '5628', 'Kundrathur', 'active' "
            "WHERE NOT EXISTS (SELECT 1 FROM blocks WHERE lgd_code = '5628')"
        ))
        bind.execute(sa.text(
            "UPDATE gram_panchayats SET block_id = 1, gp_code = COALESCE(NULLIF(gp_code, ''), 'KAR'), "
            "status = COALESCE(NULLIF(status, ''), 'approved') WHERE id = 1"
        ))

    if "user_gp_access" not in tables:
        op.create_table(
            "user_gp_access",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("gp_id", sa.Integer(), sa.ForeignKey("gram_panchayats.id"), nullable=False),
            sa.Column("role_override", sa.String(30), nullable=True),
            sa.Column("is_default", sa.Boolean(), server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("user_id", "gp_id", name="uq_user_gp_access"),
        )
        op.create_index("ix_user_gp_access_user_id", "user_gp_access", ["user_id"])
        op.create_index("ix_user_gp_access_gp_id", "user_gp_access", ["gp_id"])
        if "users" in tables:
            bind.execute(sa.text(
                "INSERT INTO user_gp_access (user_id, gp_id, is_default) "
                "SELECT id, COALESCE(gp_id, 1), 1 FROM users "
                "WHERE NOT EXISTS (SELECT 1 FROM user_gp_access a WHERE a.user_id = users.id)"
            ))

    if "stored_files" not in tables:
        op.create_table(
            "stored_files",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("gp_id", sa.Integer(), sa.ForeignKey("gram_panchayats.id"), nullable=False),
            sa.Column("file_key", sa.String(120), nullable=False, unique=True),
            sa.Column("file_url", sa.String(255), nullable=False),
            sa.Column("storage_path", sa.String(255), nullable=False),
            sa.Column("content_type", sa.String(80), nullable=False, server_default="image/jpeg"),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("entity_type", sa.String(60), nullable=True),
            sa.Column("entity_id", sa.String(60), nullable=True),
            sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_stored_files_gp_id", "stored_files", ["gp_id"])
        op.create_index("ix_stored_files_file_key", "stored_files", ["file_key"], unique=True)

    if "households" in tables:
        hh_cols = _existing_cols(bind, "households")
        if "legacy_house_id" not in hh_cols:
            with op.batch_alter_table("households") as batch_op:
                batch_op.add_column(sa.Column("legacy_house_id", sa.String(50), nullable=True))
            bind.execute(sa.text("UPDATE households SET legacy_house_id = house_id WHERE legacy_house_id IS NULL"))

    for tname in TABLES_ADDING_GP_ID:
        if tname not in tables:
            continue
        cols = _existing_cols(bind, tname)
        if "gp_id" not in cols:
            with op.batch_alter_table(tname) as batch_op:
                batch_op.add_column(sa.Column("gp_id", sa.Integer(), nullable=False, server_default="1"))
            op.create_index(f"ix_{tname}_gp_id", tname, ["gp_id"])
            bind.execute(sa.text(f"UPDATE {tname} SET gp_id = 1 WHERE gp_id IS NULL"))

    # PostgreSQL defense-in-depth Row-Level Security (RLS)
    if bind.dialect.name == "postgresql":
        for tname in TENANT_SCOPED_TABLES:
            if tname in tables or tname in ("stored_files",):
                bind.execute(sa.text(f"ALTER TABLE {tname} ENABLE ROW LEVEL SECURITY;"))
                bind.execute(sa.text(f"DROP POLICY IF EXISTS gp_tenant_isolation ON {tname};"))
                bind.execute(sa.text(
                    f"CREATE POLICY gp_tenant_isolation ON {tname} "
                    "USING (gp_id = NULLIF(current_setting('app.current_gp_id', true), '')::integer "
                    "OR current_setting('app.current_gp_id', true) IS NULL "
                    "OR current_setting('app.current_gp_id', true) = '');"
                ))


def downgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    if bind.dialect.name == "postgresql":
        for tname in TENANT_SCOPED_TABLES:
            if tname in tables:
                bind.execute(sa.text(f"DROP POLICY IF EXISTS gp_tenant_isolation ON {tname};"))
                bind.execute(sa.text(f"ALTER TABLE {tname} DISABLE ROW LEVEL SECURITY;"))

    for tname in reversed(TABLES_ADDING_GP_ID):
        if tname in tables:
            cols = _existing_cols(bind, tname)
            if "gp_id" in cols:
                try:
                    op.drop_index(f"ix_{tname}_gp_id", table_name=tname)
                except Exception:
                    pass
                with op.batch_alter_table(tname) as batch_op:
                    batch_op.drop_column("gp_id")

    if "households" in tables and "legacy_house_id" in _existing_cols(bind, "households"):
        with op.batch_alter_table("households") as batch_op:
            batch_op.drop_column("legacy_house_id")

    for tbl in ("stored_files", "user_gp_access"):
        if tbl in tables:
            op.drop_table(tbl)

    if "gram_panchayats" in tables:
        gp_cols = _existing_cols(bind, "gram_panchayats")
        with op.batch_alter_table("gram_panchayats") as batch_op:
            for col in ("status", "languages", "gp_code", "block_id"):
                if col in gp_cols:
                    batch_op.drop_column(col)

    for tbl in ("blocks", "districts", "states"):
        if tbl in tables:
            op.drop_table(tbl)
