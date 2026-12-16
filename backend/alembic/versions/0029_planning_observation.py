"""Add optional discipline preferences and generation evidence, no backfill."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0029_planning_observation"
down_revision = "0028_frequency_intent"
branch_labels = None
depends_on = None


def upgrade():
    document = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    op.create_table("planning_preference_frequencies",
        sa.Column("preference_version_id", sa.Uuid(), sa.ForeignKey("athlete_planning_preference_versions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("frequencies", document, nullable=False))
    op.create_table("planning_preview_evidence",
        sa.Column("preview_id", sa.Uuid(), sa.ForeignKey("training_plan_previews.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("payload", document, nullable=False))


def downgrade():
    op.drop_table("planning_preview_evidence")
    op.drop_table("planning_preference_frequencies")
