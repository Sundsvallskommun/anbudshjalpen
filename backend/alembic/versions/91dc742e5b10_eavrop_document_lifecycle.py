"""Track current e-Avrop files while retaining the pages used by older citations."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "91dc742e5b10"
down_revision: str | Sequence[str] | None = "b2c3d4e5f6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("source_filename", sa.Text(), nullable=True))
    op.add_column("documents", sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True))
    # Before source names were stored, only the e-Avrop importer attached these files
    # without uploaded_by. TED twins could receive them before becoming e-Avrop notices.
    op.execute("""
        UPDATE documents d SET source_filename = d.filename
        FROM notices n WHERE n.id = d.notice_id AND n.source IN ('eavrop', 'ted')
        AND d.uploaded_by IS NULL AND NOT d.is_fictitious
    """)
    # Reconcile the first authoritative file list even when the source's date is unchanged.
    op.execute("""
        UPDATE notices n SET raw = n.raw || '{"documents_need_retry": true}'::jsonb
        WHERE n.source = 'eavrop' AND EXISTS (
            SELECT 1 FROM documents d WHERE d.notice_id = n.id AND d.source_filename IS NOT NULL
        )
    """)
    op.drop_constraint("uq_documents_notice_sha256", "documents", type_="unique")
    op.create_unique_constraint(
        "uq_documents_source_content",
        "documents",
        ["notice_id", "source_filename", "sha256"],
        postgresql_nulls_not_distinct=True,
    )


def downgrade() -> None:
    # PostgreSQL refuses the old constraint if distinct source files now share bytes.
    # No source or historical citation is deleted to satisfy that constraint.
    op.create_unique_constraint("uq_documents_notice_sha256", "documents", ["notice_id", "sha256"])
    op.drop_constraint("uq_documents_source_content", "documents", type_="unique")
    op.drop_column("documents", "withdrawn_at")
    op.drop_column("documents", "source_filename")
