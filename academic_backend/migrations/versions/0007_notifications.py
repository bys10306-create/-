"""Add in-app notifications.

Revision ID: 0007_notifications
Revises: 0006_billing
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_notifications"
down_revision = "0006_billing"
branch_labels = None
depends_on = None

INSPECT = sa.inspect(op.get_bind())


def _tables() -> set:
    return set(INSPECT.get_table_names())


def _indexes(table: str) -> set:
    return {index["name"] for index in INSPECT.get_indexes(table)}


def _create_index(name: str, table: str, columns: list) -> None:
    if name not in _indexes(table):
        op.create_index(name, table, columns)


def upgrade() -> None:
    if "notifications" not in _tables():
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("type", sa.String(50), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("body", sa.Text(), nullable=True),
            sa.Column("link", sa.String(255), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
    _create_index("ix_notifications_id", "notifications", ["id"])
    _create_index("ix_notifications_user_id", "notifications", ["user_id"])
    # The bell always filters by user and unread state.
    _create_index("ix_notifications_user_unread", "notifications", ["user_id", "is_read"])


def downgrade() -> None:
    if "notifications" in _tables():
        op.drop_table("notifications")
