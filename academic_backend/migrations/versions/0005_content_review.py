"""Add human review state to AI generated content.

Revision ID: 0005_content_review
Revises: 0004_parent_links
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_content_review"
down_revision = "0004_parent_links"
branch_labels = None
depends_on = None

BIND = op.get_bind()
INSPECT = sa.inspect(BIND)

# SQLite cannot ALTER a column to add a non-null column with a server default,
# so the enum columns are added as nullable and then back-filled.
STATUS = sa.Enum("PENDING", "APPROVED", "REJECTED", "EDITED", name="reviewstatus")


def _columns(table: str) -> set:
    return {column["name"] for column in INSPECT.get_columns(table)}


def upgrade() -> None:
    if "paper_contents" not in INSPECT.get_table_names():
        return

    existing = _columns("paper_contents")

    if "review_status" not in existing:
        op.add_column("paper_contents", sa.Column("review_status", STATUS, nullable=True))
    if "reviewed_by" not in existing:
        reviewed_by = sa.Column(
            "reviewed_by",
            sa.Integer(),
            # The constraint is named because batch mode on SQLite requires it.
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_paper_contents_reviewed_by"),
            nullable=True,
        )
        if BIND.dialect.name == "sqlite":
            # SQLite cannot ALTER a table to add a foreign key. Batch mode
            # recreates the table with a copy-and-move strategy so the
            # constraint ends up in the new table definition.
            with op.batch_alter_table("paper_contents") as batch:
                batch.add_column(reviewed_by)
        else:
            op.add_column("paper_contents", reviewed_by)
    if "reviewed_at" not in existing:
        op.add_column("paper_contents", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    if "review_note" not in existing:
        op.add_column("paper_contents", sa.Column("review_note", sa.Text(), nullable=True))
    if "ai_content_data" not in existing:
        op.add_column("paper_contents", sa.Column("ai_content_data", sa.JSON(), nullable=True))

    # Existing rows were generated before the review workflow: treat them as pending.
    BIND.execute(sa.text("UPDATE paper_contents SET review_status = 'PENDING' WHERE review_status IS NULL"))
    BIND.execute(sa.text("UPDATE paper_contents SET ai_content_data = content_data WHERE ai_content_data IS NULL"))

    # SQLite cannot add a NOT NULL constraint to an existing column, so the
    # column stays nullable there. PostgreSQL gets the strict constraint that
    # the model declares.
    if BIND.dialect.name != "sqlite":
        BIND.execute(sa.text("ALTER TABLE paper_contents ALTER COLUMN review_status SET NOT NULL"))

    index_names = {index["name"] for index in INSPECT.get_indexes("paper_contents")}
    if "ix_paper_contents_review_status" not in index_names:
        op.create_index(
            "ix_paper_contents_review_status",
            "paper_contents",
            ["paper_id", "review_status"],
        )


def downgrade() -> None:
    BIND = op.get_bind()
    INSPECT = sa.inspect(BIND)
    if "paper_contents" not in INSPECT.get_table_names():
        return

    index_names = {index["name"] for index in INSPECT.get_indexes("paper_contents")}
    if "ix_paper_contents_review_status" in index_names:
        op.drop_index("ix_paper_contents_review_status", table_name="paper_contents")

    for column in ["ai_content_data", "review_note", "reviewed_at", "reviewed_by", "review_status"]:
        if column in _columns("paper_contents"):
            op.drop_column("paper_contents", column)
