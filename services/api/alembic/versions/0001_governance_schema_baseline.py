"""Baseline current NEXORA High Council schema.

This baseline is intentionally metadata-driven so a fresh database receives the
complete current schema while an existing create_all-era database receives only
missing tables and indexes. It does not alter existing columns or drop data.
"""

from alembic import op
import sqlalchemy as sa

from app import models  # noqa: F401
from app.db import Base

revision = "0001_governance_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)

    # PR #8 introduced this nullable link after the first create_all-based schema
    # had already been used. create_all does not alter existing tables, so upgrade
    # legacy databases explicitly without rebuilding or losing assignment records.
    inspector = sa.inspect(bind)
    if inspector.has_table("specialist_work_assignments"):
        columns = {column["name"] for column in inspector.get_columns("specialist_work_assignments")}
        if "cycle_reference" not in columns:
            op.add_column(
                "specialist_work_assignments",
                sa.Column("cycle_reference", sa.String(length=64), nullable=True),
            )
            existing_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("specialist_work_assignments")}
            if "ix_specialist_work_assignments_cycle_reference" not in existing_indexes:
                op.create_index(
                    "ix_specialist_work_assignments_cycle_reference",
                    "specialist_work_assignments",
                    ["cycle_reference"],
                    unique=False,
                )


def downgrade() -> None:
    raise RuntimeError(
        "The governance baseline is non-destructive and cannot be downgraded. "
        "Use a reviewed forward migration for schema changes; never drop the Council register."
    )
