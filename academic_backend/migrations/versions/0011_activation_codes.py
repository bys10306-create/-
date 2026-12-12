"""Activation codes (prepaid cards) and their redemptions.

Revision ID: 0011_activation_codes
Revises: 0010_course_marketplace
"""
from alembic import op
import sqlalchemy as sa

revision = "0011_activation_codes"
down_revision = "0010_course_marketplace"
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
    if "activation_codes" not in _tables():
        op.create_table(
            "activation_codes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("code_hash", sa.String(64), nullable=False),
            sa.Column("code_last4", sa.String(4), nullable=False),
            sa.Column("kind", sa.String(20), nullable=False),
            sa.Column("plan_id", sa.Integer(), sa.ForeignKey("plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="SET NULL"), nullable=True),
            sa.Column("face_value", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duration_days", sa.Integer(), nullable=True),
            sa.Column("batch_label", sa.String(100), nullable=True),
            sa.Column("max_uses", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("used_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("code_hash", name="uq_activation_codes_hash"),
        )
    _create_index("ix_activation_codes_id", "activation_codes", ["id"])
    _create_index("ix_activation_codes_status", "activation_codes", ["status"])
    _create_index("ix_activation_codes_batch", "activation_codes", ["batch_label"])

    if "code_redemptions" not in _tables():
        op.create_table(
            "code_redemptions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("code_id", sa.Integer(), sa.ForeignKey("activation_codes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("subscription_id", sa.Integer(), sa.ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("course_purchase_id", sa.Integer(), sa.ForeignKey("course_purchases.id", ondelete="SET NULL"), nullable=True),
            sa.Column("enrollment_id", sa.Integer(), sa.ForeignKey("enrollments.id", ondelete="SET NULL"), nullable=True),
            sa.Column("redeemed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("code_id", "user_id", name="uq_code_redemptions_code_user"),
        )
    _create_index("ix_code_redemptions_id", "code_redemptions", ["id"])
    _create_index("ix_code_redemptions_user", "code_redemptions", ["user_id"])


def downgrade() -> None:
    for table in ("code_redemptions", "activation_codes"):
        if table in _tables():
            op.drop_table(table)
