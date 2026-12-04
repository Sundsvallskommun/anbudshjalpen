"""Limit existing workshop profiles and retain question counts after purging the text."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d6f4a8c219b7"
down_revision: str | Sequence[str] | None = "d60a35c14b29"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("question_logs", "question", existing_type=sa.Text(), nullable=True)
    # Previously purged lab text and genuinely anonymous examples have identical provenance.
    op.execute("UPDATE question_logs SET question = NULL WHERE company_id IS NULL")
    # Earlier assessments can quote fields the company has since edited. Keep dismissal and mail state.
    op.execute(
        """UPDATE match_assessments SET stale = true, assessment_version = NULL, prefilter_score = NULL,
                  fit = 'passar_inte', payload = '{"fit":"passar_inte","summary":"","reasons":[]}'::jsonb
           WHERE company_id IN (SELECT id FROM companies WHERE is_lab)"""
    )
    op.execute(
        """UPDATE companies SET org_number = NULL, municipalities = '{}', employees = NULL,
                  annual_turnover_sek = NULL, certifications = '{}', insurance = NULL,
                  public_references = NULL WHERE is_lab"""
    )
    op.create_check_constraint(
        "ck_lab_profile_fields",
        "companies",
        "NOT is_lab OR (org_number IS NULL AND cardinality(municipalities) = 0 AND employees IS NULL "
        "AND annual_turnover_sek IS NULL AND cardinality(certifications) = 0 AND insurance IS NULL "
        "AND public_references IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_lab_profile_fields", "companies", type_="check")
    # Restore the old schema and its counts. Purged text and profile data cannot be recovered.
    op.execute("UPDATE question_logs SET question = '' WHERE question IS NULL")
    op.alter_column("question_logs", "question", existing_type=sa.Text(), nullable=False)
