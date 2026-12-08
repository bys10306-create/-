"""Student chat: sheets sent from the chat, objections, chat messages.

Revision ID: 0009_student_chat
Revises: 0008_handwritten_grading
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_student_chat"
down_revision = "0008_handwritten_grading"
branch_labels = None
depends_on = None

INSPECT = sa.inspect(op.get_bind())
SUBS = "handwritten_submissions"
MSGS = "chat_messages"


def _columns(table: str) -> set:
    return {column["name"] for column in INSPECT.get_columns(table)}


def upgrade() -> None:
    existing = _columns(SUBS)
    with op.batch_alter_table(SUBS) as batch:
        if "source" not in existing:
            batch.add_column(sa.Column("source", sa.String(10), nullable=False, server_default="teacher"))
        if "objection_status" not in existing:
            batch.add_column(sa.Column("objection_status", sa.String(10), nullable=True))
        if "objection_text" not in existing:
            batch.add_column(sa.Column("objection_text", sa.Text(), nullable=True))
        if "objection_at" not in existing:
            batch.add_column(sa.Column("objection_at", sa.DateTime(timezone=True), nullable=True))

    if MSGS not in set(INSPECT.get_table_names()):
        op.create_table(
            MSGS,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("role", sa.String(10), nullable=False),
            sa.Column("kind", sa.String(12), nullable=False, server_default="text"),
            sa.Column("content", sa.Text(), nullable=False, server_default=""),
            sa.Column("submission_id", sa.Integer(), sa.ForeignKey(f"{SUBS}.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_chat_messages_id", MSGS, ["id"])
        op.create_index("ix_chat_messages_user_id_id", MSGS, ["user_id", "id"])


def downgrade() -> None:
    if MSGS in set(INSPECT.get_table_names()):
        op.drop_table(MSGS)
    existing = _columns(SUBS)
    with op.batch_alter_table(SUBS) as batch:
        for name in ("objection_at", "objection_text", "objection_status", "source"):
            if name in existing:
                batch.drop_column(name)
