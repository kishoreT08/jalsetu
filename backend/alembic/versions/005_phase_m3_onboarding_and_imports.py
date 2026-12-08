"""005_phase_m3_onboarding_and_imports

Revision ID: 005_phase_m3_onboarding_and_imports
Revises: 004_phase_m2_rollups_and_roles
Create Date: 2026-12-08 08:30:00.000000

Reversible Phase M3 migration:
1. Adds indexed external_key columns on households, water_sources, water_bodies,
   public_buildings, and household_water_bills for idempotent bulk re-imports.
2. Creates lgd_directory, otp_verifications, gp_registration_requests,
   data_import_batches, and data_import_items tables.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "005_phase_m3_onboarding_and_imports"
down_revision: Union[str, None] = "004_phase_m2_rollups_and_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EXTERNAL_KEY_TABLES = [
    "households",
    "water_sources",
    "water_bodies",
    "public_buildings",
    "household_water_bills",
]


def _existing_tables(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _existing_cols(bind, table: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    for tbl in EXTERNAL_KEY_TABLES:
        if tbl in tables:
            cols = _existing_cols(bind, tbl)
            if "external_key" not in cols:
                op.add_column(tbl, sa.Column("external_key", sa.String(80), nullable=True))
                op.create_index(f"ix_{tbl}_external_key", tbl, ["external_key"])

    if "lgd_directory" not in tables:
        op.create_table(
            "lgd_directory",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("state_lgd_code", sa.String(30), nullable=False),
            sa.Column("state_name", sa.String(120), nullable=False),
            sa.Column("district_lgd_code", sa.String(30), nullable=False),
            sa.Column("district_name", sa.String(120), nullable=False),
            sa.Column("block_lgd_code", sa.String(30), nullable=False),
            sa.Column("block_name", sa.String(120), nullable=False),
            sa.Column("gp_lgd_code", sa.String(30), nullable=False, unique=True),
            sa.Column("gp_name", sa.String(150), nullable=False),
            sa.Column("suggested_gp_code", sa.String(12), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_lgd_directory_gp_lgd_code", "lgd_directory", ["gp_lgd_code"], unique=True)
        op.create_index("ix_lgd_directory_gp_name", "lgd_directory", ["gp_name"])
        op.create_index("ix_lgd_directory_block_lgd_code", "lgd_directory", ["block_lgd_code"])
        op.create_index("ix_lgd_directory_district_lgd_code", "lgd_directory", ["district_lgd_code"])

    if "otp_verifications" not in tables:
        op.create_table(
            "otp_verifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("phone", sa.String(20), nullable=False),
            sa.Column("purpose", sa.String(40), nullable=False, server_default="gp_registration"),
            sa.Column("otp_code_hash", sa.String(128), nullable=False),
            sa.Column("provider_name", sa.String(40), nullable=False, server_default="stub"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("verified_token", sa.String(100), nullable=True, unique=True),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("verified_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_otp_verifications_phone", "otp_verifications", ["phone"])
        op.create_index("ix_otp_verifications_verified_token", "otp_verifications", ["verified_token"], unique=True)

    if "gp_registration_requests" not in tables:
        op.create_table(
            "gp_registration_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("lgd_code", sa.String(30), nullable=False),
            sa.Column("gp_code", sa.String(12), nullable=False),
            sa.Column("gp_name", sa.String(150), nullable=False),
            sa.Column("state_lgd_code", sa.String(30), nullable=False),
            sa.Column("state_name", sa.String(120), nullable=False),
            sa.Column("district_lgd_code", sa.String(30), nullable=False),
            sa.Column("district_name", sa.String(120), nullable=False),
            sa.Column("block_lgd_code", sa.String(30), nullable=False),
            sa.Column("block_name", sa.String(120), nullable=False),
            sa.Column("gp_id", sa.Integer(), sa.ForeignKey("gram_panchayats.id"), nullable=False),
            sa.Column("applicant_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("officer_name", sa.String(120), nullable=False),
            sa.Column("officer_email", sa.String(120), nullable=False),
            sa.Column("officer_phone", sa.String(20), nullable=False),
            sa.Column("phone_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("privacy_notice_version", sa.String(40), nullable=False, server_default="DPDP-2023-M3-v1"),
            sa.Column("languages", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("reviewed_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("review_notes", sa.Text(), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_gp_registration_requests_lgd_code", "gp_registration_requests", ["lgd_code"])
        op.create_index("ix_gp_registration_requests_status", "gp_registration_requests", ["status"])
        op.create_index("ix_gp_registration_requests_block_lgd_code", "gp_registration_requests", ["block_lgd_code"])
        op.create_index("ix_gp_registration_requests_district_lgd_code", "gp_registration_requests", ["district_lgd_code"])

    if "data_import_batches" not in tables:
        op.create_table(
            "data_import_batches",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("gp_id", sa.Integer(), sa.ForeignKey("gram_panchayats.id"), nullable=False),
            sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("entity_type", sa.String(40), nullable=False),
            sa.Column("filename", sa.String(200), nullable=False),
            sa.Column("file_format", sa.String(16), nullable=False),
            sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("conflict_mode", sa.String(20), nullable=False, server_default="skip"),
            sa.Column("status", sa.String(20), nullable=False, server_default="preview"),
            sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("valid_rows", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("error_rows", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("inserted_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("updated_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("skipped_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("errors_json", sa.JSON(), nullable=False),
            sa.Column("preview_rows_json", sa.JSON(), nullable=False),
            sa.Column("quality_report_json", sa.JSON(), nullable=False),
            sa.Column("staged_payload_json", sa.JSON(), nullable=False),
            sa.Column("audit_log_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("committed_at", sa.DateTime(), nullable=True),
            sa.Column("rolled_back_at", sa.DateTime(), nullable=True),
            sa.Column("rolled_back_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        )
        op.create_index("ix_data_import_batches_gp_id", "data_import_batches", ["gp_id"])
        op.create_index("ix_data_import_batches_status", "data_import_batches", ["status"])
        op.create_index("ix_data_import_batches_entity_type", "data_import_batches", ["entity_type"])

    if "data_import_items" not in tables:
        op.create_table(
            "data_import_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("batch_id", sa.Integer(), sa.ForeignKey("data_import_batches.id"), nullable=False),
            sa.Column("gp_id", sa.Integer(), sa.ForeignKey("gram_panchayats.id"), nullable=False),
            sa.Column("entity_type", sa.String(40), nullable=False),
            sa.Column("record_id", sa.Integer(), nullable=False),
            sa.Column("external_key", sa.String(80), nullable=False),
            sa.Column("operation", sa.String(20), nullable=False),
            sa.Column("before_state_json", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_data_import_items_batch_id", "data_import_items", ["batch_id"])
        op.create_index("ix_data_import_items_gp_id", "data_import_items", ["gp_id"])
        op.create_index("ix_data_import_items_external_key", "data_import_items", ["external_key"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    for tbl in (
        "data_import_items",
        "data_import_batches",
        "gp_registration_requests",
        "otp_verifications",
        "lgd_directory",
    ):
        if tbl in tables:
            op.drop_table(tbl)

    for tbl in EXTERNAL_KEY_TABLES:
        if tbl in tables:
            cols = _existing_cols(bind, tbl)
            idx_name = f"ix_{tbl}_external_key"
            existing_idx = {ix["name"] for ix in sa.inspect(bind).get_indexes(tbl)}
            if idx_name in existing_idx:
                op.drop_index(idx_name, table_name=tbl)
            if "external_key" in cols:
                op.drop_column(tbl, "external_key")
