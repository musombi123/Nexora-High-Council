"""Create the responsibility and accountability register.

Revision ID: 0002_responsibility_register
Revises: 0001_governance_schema
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_responsibility_register"
down_revision = "0001_governance_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("responsibility_records"):
        op.create_table(
        "responsibility_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reference", sa.String(length=80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("organisational_level", sa.Integer(), nullable=False),
        sa.Column("responsibility_class", sa.String(length=32), nullable=False),
        sa.Column("scope_description", sa.Text(), nullable=False),
        sa.Column("scope_reference", sa.String(length=160), nullable=True),
        sa.Column("authority_basis_reference", sa.String(length=160), nullable=False),
        sa.Column("parent_seat_slug", sa.String(length=64), nullable=True),
        sa.Column("specialist_seat_id", sa.Integer(), sa.ForeignKey("specialist_seats.id"), nullable=True),
        sa.Column("mandate_id", sa.Integer(), sa.ForeignKey("specialist_seat_mandates.id"), nullable=True),
        sa.Column("accountable_owner_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assignee_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reviewer_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("proposed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("approved_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("deliverable", sa.Text(), nullable=False),
        sa.Column("acceptance_criteria", sa.Text(), nullable=False),
        sa.Column("authority_boundaries", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="proposed"),
        sa.Column("progress_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("submission_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("evidence_references", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("decided_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("reference", "version", name="uq_responsibility_reference_version"),
    )
        for name, columns in [
        ("ix_responsibility_records_reference", ["reference"]),
        ("ix_responsibility_records_status", ["status"]),
        ("ix_responsibility_records_parent_seat_slug", ["parent_seat_slug"]),
        ("ix_responsibility_records_specialist_seat_id", ["specialist_seat_id"]),
        ("ix_responsibility_records_mandate_id", ["mandate_id"]),
        ("ix_responsibility_records_accountable_owner_user_id", ["accountable_owner_user_id"]),
        ("ix_responsibility_records_assignee_user_id", ["assignee_user_id"]),
        ("ix_responsibility_records_reviewer_user_id", ["reviewer_user_id"]),
        ("ix_responsibility_owner_status", ["accountable_owner_user_id", "status"]),
        ("ix_responsibility_assignee_status", ["assignee_user_id", "status"]),
        ("ix_responsibility_reviewer_status", ["reviewer_user_id", "status"]),
    ]:
        op.create_index(name, "responsibility_records", columns, unique=False)

    op.create_table(
        "responsibility_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("responsibility_id", sa.Integer(), sa.ForeignKey("responsibility_records.id"), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("event_payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_responsibility_events_responsibility_id", "responsibility_events", ["responsibility_id"])
    op.create_index("ix_responsibility_events_actor_user_id", "responsibility_events", ["actor_user_id"])
    op.create_index("ix_responsibility_events_event_type", "responsibility_events", ["event_type"])


def downgrade() -> None:
    raise RuntimeError("The responsibility register is a permanent governance record. Use a reviewed forward migration; never drop responsibility history.")
