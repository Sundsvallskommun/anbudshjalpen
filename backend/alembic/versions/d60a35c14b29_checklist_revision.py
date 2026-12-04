"""Bind a buyer's decision to the exact checklist revision they reviewed."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d60a35c14b29"
down_revision: str | Sequence[str] | None = "91dc742e5b10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("checklists", sa.Column("revision", sa.Integer(), server_default="1", nullable=False))


def downgrade() -> None:
    op.drop_column("checklists", "revision")
