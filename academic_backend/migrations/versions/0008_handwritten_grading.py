"""Handwritten answer sheets graded by grader_service.

Revision ID: 0008_handwritten_grading
Revises: 0007_notifications
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_handwritten_grading"
down_revision = "0007_notifications"
branch_labels = None
depends_on = None

INSPECT = sa.inspect(op.get_bind())
TABLE = "handwritten_submissions"


def _tables() -> set:
    return set(INSPECT.get_table_names())


def _indexes(table: str) -> set:
    return {index["name"] for index in INSPECT.get_indexes(table)}


def _create_index(name: str, table: str, columns: list, unique: bool = False) -> None:
    if name not in _indexes(table):
        op.create_index(name, table, columns, unique=unique)


def upgrade() -> None:
    if TABLE not in _tables():
        op.create_table(
            TABLE,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("paper_id", sa.Integer(), sa.ForeignKey("exam_papers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("student_name", sa.String(255), nullable=False),
            sa.Column("page_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
            sa.Column("grader_job_id", sa.String(64), nullable=True),
            sa.Column("error", sa.Text(), nullable=True),
            sa.Column("transcript", sa.JSON(), nullable=True),
            sa.Column("questions", sa.JSON(), nullable=True),
            sa.Column("ai_total_score", sa.Float(), nullable=True),
            sa.Column("max_score", sa.Float(), nullable=True),
            sa.Column("feedback", sa.Text(), nullable=True),
            sa.Column("requires_review", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("review_reasons", sa.JSON(), nullable=True),
            sa.Column("segmentation", sa.String(20), nullable=True),
            sa.Column("stats", sa.JSON(), nullable=True),
            sa.Column("score_overrides", sa.JSON(), nullable=True),
            sa.Column("teacher_note", sa.Text(), nullable=True),
            sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_polled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
    _create_index("ix_handwritten_submissions_id", TABLE, ["id"])
    _create_index("ix_handwritten_submissions_grader_job_id", TABLE, ["grader_job_id"], unique=True)
    _create_index("ix_handwritten_paper_status", TABLE, ["paper_id", "status"])
    _create_index("ix_handwritten_student_id", TABLE, ["student_id"])


def downgrade() -> None:
    if TABLE in _tables():
        op.drop_table(TABLE)
