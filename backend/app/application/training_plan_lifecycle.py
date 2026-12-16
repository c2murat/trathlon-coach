from __future__ import annotations

from typing import Literal
from uuid import UUID
import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (AthleteProfile, TrainingPlan, PlannedTrainingSession,
    StructuredWorkout, PlannedSessionActivityLink, PlannedSessionManualStrengthLink)


TrainingPlanAction = Literal["activate", "complete", "archive", "restore"]


class TrainingPlanLifecycleError(ValueError):
    code = "training_plan_lifecycle_error"


class TrainingPlanNotFoundError(TrainingPlanLifecycleError):
    code = "training_plan_not_found"


class TrainingPlanInvalidTransitionError(TrainingPlanLifecycleError):
    code = "training_plan_invalid_transition"

    def __init__(self, plan: TrainingPlan, action: TrainingPlanAction):
        self.training_plan_id = plan.id
        self.current_status = plan.status
        self.requested_action = action
        super().__init__(self.code)


class TrainingPlanActiveConflictError(TrainingPlanLifecycleError):
    code = "training_plan_active_conflict"

    def __init__(self, plan: TrainingPlan):
        self.existing_training_plan_id = plan.id
        self.existing_start_date = plan.start_date
        self.existing_end_date = plan.end_date
        super().__init__(self.code)


class TrainingPlanLifecycleApplication:
    """Apply lifecycle transitions while serializing changes per athlete."""

    _targets: dict[TrainingPlanAction, str] = {
        "activate": "active",
        "complete": "completed",
        "archive": "archived",
        "restore": "draft",
    }
    _allowed = {
        ("draft", "active"),
        ("draft", "archived"),
        ("active", "completed"),
        ("active", "archived"),
        ("archived", "draft"),
    }

    def __init__(self, session: Session):
        self.session = session

    def overlapping(self, athlete_id, start, end):
        return tuple(self.session.scalars(select(TrainingPlan).where(
            TrainingPlan.athlete_profile_id == athlete_id,
            TrainingPlan.status.in_(("draft", "active")),
            TrainingPlan.start_date <= end, TrainingPlan.end_date >= start,
        ).order_by(TrainingPlan.start_date, TrainingPlan.id).execution_options(populate_existing=True)).all())

    def conflict_details(self, plan, start, end):
        rows = tuple(self.session.scalars(select(PlannedTrainingSession).where(
            PlannedTrainingSession.training_plan_id == plan.id,
            PlannedTrainingSession.athlete_profile_id == plan.athlete_profile_id,
        ).order_by(PlannedTrainingSession.id).execution_options(populate_existing=True)).all())
        ids = tuple(row.id for row in rows)
        links = []
        for model in (PlannedSessionActivityLink, PlannedSessionManualStrengthLink):
            links.extend((model.__tablename__, str(row.id), str(row.planned_training_session_id))
                for row in self.session.scalars(select(model).where(model.planned_training_session_id.in_(ids)).execution_options(populate_existing=True)))
        workouts = tuple(self.session.scalars(select(StructuredWorkout).where(
            StructuredWorkout.planned_training_session_id.in_(ids)).order_by(StructuredWorkout.id).execution_options(populate_existing=True)))
        # A reviewed token changes if the plan, schedule, workouts or links change.
        review = [str(plan.id), plan.title, plan.status, str(plan.start_date), str(plan.end_date), str(plan.updated_at),
            [(str(r.id),str(r.scheduled_date),r.status,r.planned_duration_seconds,str(r.updated_at)) for r in rows],
            [(str(w.id),w.definition,str(w.updated_at)) for w in workouts], sorted(links)]
        affected = {str(r.id) for r in rows if start <= r.scheduled_date <= end}
        return {"plan_id":str(plan.id), "title":plan.title, "status":plan.status,
            "start_date":plan.start_date.isoformat(), "end_date":plan.end_date.isoformat(),
            "overlap_start":max(start,plan.start_date).isoformat(), "overlap_end":min(end,plan.end_date).isoformat(),
            "total_sessions":len(rows), "affected_sessions":len(affected),
            "sessions_before":sum(r.scheduled_date < start for r in rows),
            "sessions_after":sum(r.scheduled_date > end for r in rows),
            "linked_sessions":len({sid for _,_,sid in links}),
            "affected_linked_sessions":len({sid for _,_,sid in links if sid in affected}),
            "review_token":hashlib.sha256(json.dumps(review,sort_keys=True,default=str).encode()).hexdigest(),
            "available_options":["keep", "archive_entire_plan", "new_preview"]}

    def stage_archive(self, plan):
        """Use the lifecycle rules inside the caller's transaction; never commit."""
        if (plan.status, "archived") not in self._allowed:
            raise TrainingPlanInvalidTransitionError(plan, "archive")
        plan.status = "archived"

    def transition(self, *, plan_id: UUID, athlete_id: UUID, action: TrainingPlanAction) -> TrainingPlan:
        try:
            # Keep this lock order aligned with preview acceptance: athlete first,
            # then the athlete-scoped plan. PostgreSQL holds both until commit.
            athlete = self.session.scalar(
                select(AthleteProfile)
                .where(AthleteProfile.id == athlete_id)
                .with_for_update()
            )
            if athlete is None:
                raise TrainingPlanNotFoundError()

            plan = self.session.scalar(
                select(TrainingPlan)
                .where(
                    TrainingPlan.id == plan_id,
                    TrainingPlan.athlete_profile_id == athlete_id,
                )
                .with_for_update()
            )
            if plan is None:
                raise TrainingPlanNotFoundError()

            target = self._targets[action]
            if plan.status == target:
                return plan
            if (plan.status, target) not in self._allowed:
                raise TrainingPlanInvalidTransitionError(plan, action)

            if target == "active":
                existing = self.session.scalar(
                    select(TrainingPlan)
                    .where(
                        TrainingPlan.athlete_profile_id == athlete_id,
                        TrainingPlan.status == "active",
                        TrainingPlan.id != plan.id,
                    )
                    .order_by(TrainingPlan.start_date, TrainingPlan.id)
                    .limit(1)
                )
                if existing is not None:
                    raise TrainingPlanActiveConflictError(existing)

            if action == "restore":
                conflicts = [p for p in self.overlapping(athlete_id,plan.start_date,plan.end_date) if p.id != plan.id]
                if conflicts:
                    error = TrainingPlanActiveConflictError(conflicts[0])
                    error.code = "training_plan_restore_conflict"
                    raise error

            if target == "archived":
                self.stage_archive(plan)
            else:
                plan.status = target
            self.session.commit()
            self.session.refresh(plan)
            return plan
        except Exception:
            self.session.rollback()
            raise
