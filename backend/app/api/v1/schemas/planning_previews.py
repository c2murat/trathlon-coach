from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.domains.planning.contracts import PlanningPreferences
from app.domains.planning.engine_choice import EngineChoice
from app.domains.planning.preview import TrainingPlanPreviewArtifact


class PlanningPreviewCreate(BaseModel):
    engine: EngineChoice | None = None
    planning_date: date
    start_date: date
    horizon_end_date: date | None = None
    goal_ids: tuple[UUID, ...] = Field(min_length=1)
    preferences: PlanningPreferences | None = None


class PlanArchiveConfirmation(BaseModel):
    plan_id: UUID
    review_token: str = Field(pattern=r"^[0-9a-f]{64}$")
    acknowledge_full_archive: bool
    acknowledge_outside_horizon: bool = False


class PlanningPreviewAccept(BaseModel):
    expected_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    archive_conflicts: list[PlanArchiveConfirmation] | None = Field(default=None, max_length=50)


class PlanningPreviewResponse(BaseModel):
    id: UUID
    status: str
    created_at: datetime
    accepted_at: datetime | None
    accepted_training_plan_id: UUID | None
    artifact: TrainingPlanPreviewArtifact


class TrainingPlanAcceptedResponse(BaseModel):
    training_plan_id: UUID
    preview_id: UUID
    status: str
