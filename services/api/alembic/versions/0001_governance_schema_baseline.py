"""Baseline current NEXORA High Council schema.

This baseline is intentionally metadata-driven so a fresh database receives the
complete current schema while an existing create_all-era database receives only
missing tables and indexes. It does not alter existing columns or drop data.
"""

from alembic import op

from app import models  # noqa: F401
from app.db import Base

revision = "0001_governance_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    raise RuntimeError(
        "The governance baseline is non-destructive and cannot be downgraded. "
        "Use a reviewed forward migration for schema changes; never drop the Council register."
    )
