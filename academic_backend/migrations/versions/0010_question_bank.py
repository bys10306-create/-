"""Question bank: ministry questions, review state and student attempts.

Revision ID: 0010_question_bank
Revises: 0009_student_chat
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_question_bank"
down_revision = "0009_student_chat"
branch_labels = None
depends_on = None

INSPECT = sa.inspect(op.get_bind())
QUESTIONS = "questions"
ATTEMPTS = "question_attempts"


def _indexes(table: str) -> set:
    return {index["name"] for index in INSPECT.get_indexes(table)}


def upgrade() -> None:
    tables = set(INSPECT.get_table_names())

    if QUESTIONS not in tables:
        op.create_table(
            QUESTIONS,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("subject", sa.String(100), nullable=False),
            sa.Column("grade_level", sa.String(50), nullable=False, server_default="السادس الإعدادي"),
            sa.Column("branch", sa.String(50), nullable=True),
            sa.Column("chapter", sa.String(255), nullable=True),
            sa.Column("topic", sa.String(255), nullable=True),
            sa.Column("source", sa.String(20), nullable=False, server_default="custom"),
            sa.Column("year", sa.Integer(), nullable=True),
            sa.Column("difficulty", sa.String(10), nullable=False, server_default="medium"),
            sa.Column("question_type", sa.String(20), nullable=False, server_default="mcq"),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("options", sa.JSON(), nullable=True),
            sa.Column("correct_answer", sa.JSON(), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("review_note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_questions_id", QUESTIONS, ["id"])
        op.create_index("ix_questions_subject_chapter", QUESTIONS, ["subject", "chapter"])
        op.create_index("ix_questions_status_subject", QUESTIONS, ["status", "subject"])
        op.create_index("ix_questions_year", QUESTIONS, ["year"])
    else:
        existing = _indexes(QUESTIONS)
        for name, columns in (
            ("ix_questions_subject_chapter", ["subject", "chapter"]),
            ("ix_questions_status_subject", ["status", "subject"]),
            ("ix_questions_year", ["year"]),
        ):
            if name not in existing:
                op.create_index(name, QUESTIONS, columns)

    if ATTEMPTS not in tables:
        op.create_table(
            ATTEMPTS,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("question_id", sa.Integer(), sa.ForeignKey(f"{QUESTIONS}.id", ondelete="CASCADE"), nullable=False),
            sa.Column("answer", sa.JSON(), nullable=True),
            sa.Column("is_correct", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("score", sa.Float(), nullable=False, server_default="0"),
            sa.Column("graded_by", sa.String(10), nullable=False, server_default="auto"),
            sa.Column("feedback", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_question_attempts_id", ATTEMPTS, ["id"])
        op.create_index("ix_question_attempts_user_id_id", ATTEMPTS, ["user_id", "id"])
        op.create_index("ix_question_attempts_question_id", ATTEMPTS, ["question_id"])


def downgrade() -> None:
    tables = set(INSPECT.get_table_names())
    if ATTEMPTS in tables:
        op.drop_table(ATTEMPTS)
    if QUESTIONS in tables:
        op.drop_table(QUESTIONS)
