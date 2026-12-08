"""Add subscriptions, plans, invoices and usage counters.

Revision ID: 0006_billing
Revises: 0005_content_review
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_billing"
down_revision = "0005_content_review"
branch_labels = None
depends_on = None

BIND = op.get_bind()
INSPECT = sa.inspect(BIND)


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
    tables = _tables()

    if "plans" not in tables:
        op.create_table(
            "plans",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("code", sa.String(50), nullable=False),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("audience", sa.String(20), nullable=False, server_default="student"),
            sa.Column("price_monthly", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(10), nullable=False, server_default="IQD"),
            sa.Column("duration_days", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("is_free", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            # -1 means unlimited so limit arithmetic stays simple.
            sa.Column("max_courses", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_enrolled_courses", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_students", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_storage_mb", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_ai_generations_per_month", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("code", name="uq_plans_code"),
        )
    _create_index("ix_plans_id", "plans", ["id"])
    _create_index("ix_plans_code", "plans", ["code"])
    _create_index("ix_plans_audience_active", "plans", ["audience", "is_active"])

    if "subscriptions" not in _tables():
        op.create_table(
            "subscriptions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("plan_id", sa.Integer(), sa.ForeignKey("plans.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("auto_renew", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("seats", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("provider", sa.String(50), nullable=False, server_default="manual"),
            sa.Column("external_id", sa.String(255), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
    _create_index("ix_subscriptions_id", "subscriptions", ["id"])
    _create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])
    _create_index("ix_subscriptions_plan_id", "subscriptions", ["plan_id"])
    _create_index("ix_subscriptions_user_status", "subscriptions", ["user_id", "status"])

    if "invoices" not in _tables():
        op.create_table(
            "invoices",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("number", sa.String(50), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("subscription_id", sa.Integer(), sa.ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("plan_id", sa.Integer(), sa.ForeignKey("plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(10), nullable=False, server_default="IQD"),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("provider", sa.String(50), nullable=False, server_default="manual"),
            sa.Column("provider_ref", sa.String(255), nullable=True),
            sa.Column("payment_method", sa.String(50), nullable=True),
            sa.Column("period_start", sa.DateTime(timezone=True), nullable=True),
            sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
            sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("number", name="uq_invoices_number"),
        )
    _create_index("ix_invoices_id", "invoices", ["id"])
    _create_index("ix_invoices_number", "invoices", ["number"])
    _create_index("ix_invoices_user_id", "invoices", ["user_id"])
    _create_index("ix_invoices_status", "invoices", ["status"])

    if "usage_counters" not in _tables():
        op.create_table(
            "usage_counters",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("period", sa.String(7), nullable=False),
            sa.Column("ai_generations", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("storage_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("user_id", "period", name="uq_usage_counters_user_period"),
        )
    _create_index("ix_usage_counters_id", "usage_counters", ["id"])
    _create_index("ix_usage_counters_user_id", "usage_counters", ["user_id"])

    if "payment_events" not in _tables():
        op.create_table(
            "payment_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("provider", sa.String(50), nullable=False),
            sa.Column("event_type", sa.String(100), nullable=False),
            sa.Column("external_id", sa.String(255), nullable=True),
            sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True),
            sa.Column("payload", sa.Text(), nullable=True),
            sa.Column("accepted", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
    _create_index("ix_payment_events_id", "payment_events", ["id"])
    _create_index("ix_payment_events_external_id", "payment_events", ["external_id"])
    _create_index("ix_payment_events_invoice_id", "payment_events", ["invoice_id"])


def downgrade() -> None:
    for table in ("payment_events", "usage_counters", "invoices", "subscriptions", "plans"):
        if table in _tables():
            op.drop_table(table)
