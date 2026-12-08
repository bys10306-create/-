"""Add integrity constraints and query indexes.

Revision ID: 0002_harden
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_harden"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


_INDEXES = {
    "users": [("ix_users_username", ["username"], False), ("ix_users_email", ["email"], False)],
    "courses": [("ix_courses_instructor_id", ["instructor_id"], False), ("ix_courses_published", ["is_published"], False)],
    "lessons": [("ix_lessons_course_order", ["course_id", "order"], False)],
    "exam_papers": [("ix_exam_papers_owner_status", ["owner_id", "status"], False)],
    "paper_contents": [
        ("ix_paper_contents_paper_id", ["paper_id"], False),
        ("uq_paper_contents_paper_type", ["paper_id", "content_type"], True),
    ],
    "processing_logs": [("ix_processing_logs_paper_id", ["paper_id"], False)],
    "exam_attempts": [
        ("ix_exam_attempts_paper_id", ["paper_id"], False),
        ("ix_exam_attempts_user_id", ["user_id"], False),
    ],
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Old databases may contain duplicate generated rows. Keep the newest row
    # for each paper/content type before adding the unique constraint.
    # Preserve the additive changes that were previously applied by the
    # handwritten migration helper in database.py.
    if "exam_papers" in inspector.get_table_names():
        columns = {item["name"] for item in inspector.get_columns("exam_papers")}
        if "tags" not in columns:
            op.add_column("exam_papers", sa.Column("tags", sa.String(length=500), nullable=True))
        if "owner_id" not in columns:
            op.add_column(
                "exam_papers",
                sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            )
    if "lessons" in inspector.get_table_names():
        lesson_columns = {item["name"] for item in inspector.get_columns("lessons")}
        if "summary" not in lesson_columns:
            op.add_column("lessons", sa.Column("summary", sa.Text(), nullable=True))

    if "paper_contents" in inspector.get_table_names():
        duplicate_rows = bind.execute(sa.text(
            "SELECT id, paper_id, content_type FROM paper_contents "
            "ORDER BY paper_id, content_type, id"
        )).mappings()
        seen = set()
        for row in duplicate_rows:
            key = (row["paper_id"], row["content_type"])
            if key in seen:
                bind.execute(sa.text("DELETE FROM paper_contents WHERE id = :id"), {"id": row["id"]})
            else:
                seen.add(key)

    for table_name, indexes in _INDEXES.items():
        if table_name not in inspector.get_table_names():
            continue
        existing_indexes = {item["name"] for item in inspector.get_indexes(table_name)}
        existing_unique_constraints = {
            item["name"] for item in inspector.get_unique_constraints(table_name)
        }
        for index_name, columns, unique in indexes:
            if index_name in existing_indexes or index_name in existing_unique_constraints:
                continue
            op.create_index(index_name, table_name, columns, unique=unique)


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table_name, indexes in reversed(_INDEXES.items()):
        existing_indexes = {item["name"] for item in inspector.get_indexes(table_name)}
        for index_name, _, _ in reversed(indexes):
            if index_name in existing_indexes:
                op.drop_index(index_name, table_name=table_name)
