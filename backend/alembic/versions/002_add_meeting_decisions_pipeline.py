"""002_add_meeting_decisions_pipeline

Revision ID: 002_add_meeting_decisions_pipeline
Revises: 001_initial_schema
Create Date: 2026-11-29 23:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '002_add_meeting_decisions_pipeline'
down_revision: Union[str, None] = '001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # meetings table: add title
    try:
        op.add_column('meetings', sa.Column('title', sa.String(length=200), nullable=True))
    except Exception:
        pass

    # meeting_decisions table: add pipeline fields
    try:
        op.add_column('meeting_decisions', sa.Column('discussion_notes', sa.Text(), nullable=True))
    except Exception:
        pass
    try:
        op.add_column('meeting_decisions', sa.Column('responsible_person', sa.String(length=150), nullable=True))
    except Exception:
        pass
    try:
        op.add_column('meeting_decisions', sa.Column('deadline', sa.Date(), nullable=True))
    except Exception:
        pass
    try:
        op.add_column('meeting_decisions', sa.Column('status', sa.String(length=30), server_default="not_discussed", nullable=False))
    except Exception:
        pass
    try:
        op.add_column('meeting_decisions', sa.Column('carried_from_meeting_id', sa.Integer(), sa.ForeignKey('meetings.id'), nullable=True))
    except Exception:
        pass

def downgrade() -> None:
    pass
