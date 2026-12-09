"""Add the High Council ↔ Foundry execution bridge.

Revision ID: 0003_foundry_integration
Revises: 0002_responsibility_register
"""
from alembic import op

from app import models  # noqa: F401 — register integration ORM tables.
from app.db import Base

revision = "0003_foundry_integration"
down_revision = "0002_responsibility_register"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    raise RuntimeError(
        "Foundry execution links and event history are audit records. "
        "Use a reviewed forward migration; never drop integration history."
    )
