"""Optional additive storage; never part of a preview artifact."""
from uuid import UUID
from sqlalchemy import ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, JSON_DOCUMENT


class PlanningPreferenceFrequencies(Base):
    __tablename__ = "planning_preference_frequencies"
    preference_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("athlete_planning_preference_versions.id", ondelete="CASCADE"), primary_key=True)
    frequencies: Mapped[dict] = mapped_column(JSON_DOCUMENT, nullable=False)


class PlanningPreviewEvidence(Base):
    __tablename__ = "planning_preview_evidence"
    preview_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("training_plan_previews.id", ondelete="CASCADE"), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON_DOCUMENT, nullable=False)
