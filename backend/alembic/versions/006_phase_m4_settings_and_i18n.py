"""006_phase_m4_settings_and_i18n

Revision ID: 006_phase_m4_settings_and_i18n
Revises: 005_phase_m3_onboarding_and_imports
Create Date: 2026-12-08 08:50:00.000000

Reversible Phase M4 migration:
1. Adds numerator_description, denominator_description, yes_no_criteria on indicators
   so Theme 4 indicator definitions load cleanly from JSON without code changes.
2. Creates scoped_setting_versions and translation_overrides tables.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "006_phase_m4_settings_and_i18n"
down_revision: Union[str, None] = "005_phase_m3_onboarding_and_imports"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_tables(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _existing_cols(bind, table: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    if "indicators" in tables:
        cols = _existing_cols(bind, "indicators")
        if "numerator_description" not in cols:
            op.add_column("indicators", sa.Column("numerator_description", sa.Text(), nullable=True))
        if "denominator_description" not in cols:
            op.add_column("indicators", sa.Column("denominator_description", sa.Text(), nullable=True))
        if "yes_no_criteria" not in cols:
            op.add_column("indicators", sa.Column("yes_no_criteria", sa.Text(), nullable=True))

    if "scoped_setting_versions" not in tables:
        op.create_table(
            "scoped_setting_versions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("scope_level", sa.String(20), nullable=False),
            sa.Column("scope_id", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("effective_from", sa.DateTime(), nullable=False),
            sa.Column("settings_json", sa.JSON(), nullable=False),
            sa.Column("change_reason", sa.String(255), nullable=True),
            sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("scope_level", "scope_id", "version", name="uq_scoped_setting_ver"),
        )
        op.create_index("ix_scoped_setting_versions_scope_level", "scoped_setting_versions", ["scope_level"])
        op.create_index("ix_scoped_setting_versions_scope_id", "scoped_setting_versions", ["scope_id"])
        op.create_index("ix_scoped_setting_versions_effective_from", "scoped_setting_versions", ["effective_from"])
        op.create_index("ix_scoped_setting_versions_is_active", "scoped_setting_versions", ["is_active"])

    if "translation_overrides" not in tables:
        op.create_table(
            "translation_overrides",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("language_code", sa.String(16), nullable=False),
            sa.Column("scope_level", sa.String(20), nullable=False, server_default="global"),
            sa.Column("scope_id", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("translation_key", sa.String(120), nullable=False),
            sa.Column("translated_text", sa.Text(), nullable=False),
            sa.Column("is_machine_generated", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("language_code", "scope_level", "scope_id", "translation_key", name="uq_trans_override"),
        )
        op.create_index("ix_translation_overrides_language_code", "translation_overrides", ["language_code"])
        op.create_index("ix_translation_overrides_scope_level", "translation_overrides", ["scope_level"])
        op.create_index("ix_translation_overrides_scope_id", "translation_overrides", ["scope_id"])
        op.create_index("ix_translation_overrides_translation_key", "translation_overrides", ["translation_key"])
        op.create_index("ix_translation_overrides_needs_review", "translation_overrides", ["needs_review"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = _existing_tables(bind)

    if "translation_overrides" in tables:
        op.drop_table("translation_overrides")
    if "scoped_setting_versions" in tables:
        op.drop_table("scoped_setting_versions")
    if "indicators" in tables:
        cols = _existing_cols(bind, "indicators")
        for col in ("yes_no_criteria", "denominator_description", "numerator_description"):
            if col in cols:
                op.drop_column("indicators", col)
