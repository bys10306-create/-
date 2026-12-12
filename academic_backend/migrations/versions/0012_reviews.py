"""Course/instructor reviews and denormalized rating aggregates on courses.

Revision ID: 0012_reviews
Revises: 0011_activation_codes
"""
from alembic import op
import sqlalchemy as sa

revision = "0012_reviews"
down_revision = "0011_activation_codes"
branch_labels = None
depends_on = None

INSPECT = sa.inspect(op.get_bind())


def _tables() -> set:
    return set(INSPECT.get_table_names())


def _columns(table: str) -> set:
    return {column["name"] for column in INSPECT.get_columns(table)}


def _indexes(table: str) -> set:
    return {index["name"] for index in INSPECT.get_indexes(table)}


def _create_index(name: str, table: str, columns: list) -> None:
    if name not in _indexes(table):
        op.create_index(name, table, columns)


def upgrade() -> None:
    if "course_reviews" not in _tables():
        op.create_table(
            "course_reviews",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("enrollment_id", sa.Integer(), sa.ForeignKey("enrollments.id", ondelete="SET NULL"), nullable=True),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="visible"),
            sa.Column("hide_reason", sa.String(500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("course_id", "user_id", name="uq_course_reviews_course_user"),
            sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_course_reviews_rating"),
        )
    _create_index("ix_course_reviews_id", "course_reviews", ["id"])
    _create_index("ix_course_reviews_course_status", "course_reviews", ["course_id", "status"])

    if "instructor_reviews" not in _tables():
        op.create_table(
            "instructor_reviews",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="visible"),
            sa.Column("hide_reason", sa.String(500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("teacher_id", "user_id", name="uq_instructor_reviews_teacher_user"),
            sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_instructor_reviews_rating"),
        )
    _create_index("ix_instructor_reviews_id", "instructor_reviews", ["id"])
    _create_index("ix_instructor_reviews_teacher_status", "instructor_reviews", ["teacher_id", "status"])

    existing = _columns("courses")
    with op.batch_alter_table("courses") as batch:
        if "average_rating" not in existing:
            batch.add_column(sa.Column("average_rating", sa.Float(), nullable=False, server_default="0"))
        if "ratings_count" not in existing:
            batch.add_column(sa.Column("ratings_count", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    existing = _columns("courses")
    with op.batch_alter_table("courses") as batch:
        for name in ("ratings_count", "average_rating"):
            if name in existing:
                batch.drop_column(name)
    for table in ("instructor_reviews", "course_reviews"):
        if table in _tables():
            op.drop_table(table)
