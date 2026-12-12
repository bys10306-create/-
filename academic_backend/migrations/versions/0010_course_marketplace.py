"""Course marketplace: paid purchases, teacher earnings and payouts.

Revision ID: 0010_course_marketplace
Revises: 0009_student_chat
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_course_marketplace"
down_revision = "0009_student_chat"
branch_labels = None
depends_on = None

BIND = op.get_bind()
INSPECT = sa.inspect(BIND)


def _tables() -> set:
    return set(INSPECT.get_table_names())


def _indexes(table: str) -> set:
    return {index["name"] for index in INSPECT.get_indexes(table)}


def _create_index(name: str, table: str, columns: list) -> None:
    if name not in _indexes(table):
        op.create_index(name, table, columns)


def upgrade() -> None:
    tables = _tables()

    if "course_purchases" not in tables:
        op.create_table(
            "course_purchases",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True),
            sa.Column("amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(10), nullable=False, server_default="IQD"),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("course_id", "student_id", name="uq_course_purchases_course_student"),
            sa.UniqueConstraint("invoice_id", name="uq_course_purchases_invoice"),
        )
    _create_index("ix_course_purchases_id", "course_purchases", ["id"])
    _create_index("ix_course_purchases_student", "course_purchases", ["student_id"])
    _create_index("ix_course_purchases_status", "course_purchases", ["status"])

    if "payouts" not in _tables():
        op.create_table(
            "payouts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(20), nullable=False, server_default="requested"),
            sa.Column("method", sa.String(50), nullable=False, server_default="manual"),
            sa.Column("reference", sa.String(255), nullable=True),
            sa.Column("note", sa.String(1000), nullable=True),
            sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("processed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        )
    _create_index("ix_payouts_id", "payouts", ["id"])
    _create_index("ix_payouts_teacher_status", "payouts", ["teacher_id", "status"])
    _create_index("ix_payouts_status", "payouts", ["status"])

    if "teacher_earnings" not in _tables():
        op.create_table(
            "teacher_earnings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="SET NULL"), nullable=True),
            sa.Column(
                "purchase_id",
                sa.Integer(),
                sa.ForeignKey("course_purchases.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("platform_fee", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("net_amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("commission_percent", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("available_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("purchase_id", name="uq_teacher_earnings_purchase"),
        )
    _create_index("ix_teacher_earnings_id", "teacher_earnings", ["id"])
    _create_index("ix_teacher_earnings_teacher_status", "teacher_earnings", ["teacher_id", "status"])
    _create_index("ix_teacher_earnings_course", "teacher_earnings", ["course_id"])


def downgrade() -> None:
    for table in ("teacher_earnings", "payouts", "course_purchases"):
        if table in _tables():
            op.drop_table(table)
