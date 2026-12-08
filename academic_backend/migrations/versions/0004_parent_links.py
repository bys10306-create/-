"""Add parent-to-student links.

Revision ID: 0004_parent_links
Revises: 0003_progress
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_parent_links"
down_revision = "0003_progress"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "parent_student_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("parent_id", "student_id", name="uq_parent_student_link"),
    )
    op.create_index("ix_parent_student_links_id", "parent_student_links", ["id"])
    op.create_index("ix_parent_student_links_parent_id", "parent_student_links", ["parent_id"])
    op.create_index("ix_parent_student_links_student_id", "parent_student_links", ["student_id"])


def downgrade() -> None:
    op.drop_table("parent_student_links")
