"""Mock exams: timed practice exam sessions.

Revision ID: 0011_practice_exams
Revises: 0010_question_bank
"""
from alembic import op
import sqlalchemy as sa

revision = "0011_practice_exams"
down_revision = "0010_question_bank"
branch_labels = None
depends_on = None

INSPECT = sa.inspect(op.get_bind())
TABLE = "practice_exams"


def upgrade() -> None:
    if TABLE in set(INSPECT.get_table_names()):
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject", sa.String(100), nullable=True),
        sa.Column("chapter", sa.String(255), nullable=True),
        sa.Column("difficulty", sa.String(10), nullable=True),
        sa.Column("question_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("question_ids", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="in_progress"),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("results", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_practice_exams_id", TABLE, ["id"])
    op.create_index("ix_practice_exams_user_id_id", TABLE, ["user_id", "id"])


def downgrade() -> None:
    if TABLE in set(INSPECT.get_table_names()):
        op.drop_table(TABLE)
