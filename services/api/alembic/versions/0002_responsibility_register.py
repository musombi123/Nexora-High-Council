"""Create responsibility records and append-only lifecycle history.

Revision ID: 0002_responsibility_register
Revises: 0001_governance_schema
"""
from alembic import op

from app import models  # noqa: F401 — register the new ORM tables.
from app.db import Base

revision = "0002_responsibility_register"
down_revision = "0001_governance_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The baseline migration is metadata-driven. On a fresh database it may
    # already have created these tables; on an established 0001 database this
    # creates only the new tables and indexes. Existing records are untouched.
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    raise RuntimeError(
        "The responsibility register is a permanent governance record. "
        "Use a reviewed forward migration; never drop responsibility history."
    )
