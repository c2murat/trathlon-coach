from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies.athlete_permissions import AthleteCapability, require_athlete_capability
from app.api.dependencies.current_athlete import CurrentAthleteContext
from app.api.v1.schemas.planning_previews import (
    PlanningPreviewAccept, PlanningPreviewCreate, PlanningPreviewResponse,
    TrainingPlanAcceptedResponse,
)
from app.application.planning_preview import (
    PlanningPreviewApplication, PlanningPreviewAthleteMismatchError,
    PlanningPreviewBlockedError, PlanningPreviewFingerprintMismatchError,
    PlanningPreviewGoalInvalidError, PlanningPreviewNotFoundError, PlanningPreviewLoadNotReconciledError,
    TrainingPlanOverlapError, VISIBLE_TRAINING_PLAN_STATUSES, PlanningConflictReviewChangedError,
)
from app.application.training_plan_lifecycle import (
    TrainingPlanActiveConflictError, TrainingPlanInvalidTransitionError,
    TrainingPlanLifecycleApplication, TrainingPlanNotFoundError,
)
from app.db.session import get_db_session
from app.db.models import PlannedTrainingSession, StructuredWorkout, TrainingPlan, TrainingPlanGoal
from app.domains.planning.contracts import PlanningRequest
from app.core.settings import Settings, get_settings
from app.application.controlled_planning import modes
from app.application.preview_evaluation import observe_preview, configured_policy, stored_policy
from app.application.planning_observation_storage import preview_evidence
from app.api.v1.schemas.preview_evaluation import PlanningEvaluationResponse
import logging


router = APIRouter(prefix="/planning/previews", tags=["planning-previews"])
training_plans_router = APIRouter(prefix="/training-plans", tags=["training-plans"])
read = require_athlete_capability(AthleteCapability.READ_TRAINING_PLANNING)
generate = require_athlete_capability(AthleteCapability.GENERATE_TRAINING_PLAN)


def _response(app: PlanningPreviewApplication, row) -> PlanningPreviewResponse:
    accepted_plan = row.accepted_training_plan
    return PlanningPreviewResponse(
        id=row.id, status=row.status, created_at=row.created_at,
        accepted_at=row.accepted_at,
        accepted_training_plan_id=accepted_plan.id if accepted_plan is not None else None,
        artifact=app.artifact(row),
    )


def _raise(error: Exception):
    if isinstance(error, PlanningConflictReviewChangedError):
        raise HTTPException(status_code=409, detail={"code":error.code}) from None
    if isinstance(error, PlanningPreviewNotFoundError):
        raise HTTPException(status_code=404, detail={"code": error.code}) from None
    if isinstance(error, PlanningPreviewAthleteMismatchError):
        raise HTTPException(status_code=403, detail={"code": error.code}) from None
    if isinstance(error, PlanningPreviewFingerprintMismatchError):
        raise HTTPException(status_code=409, detail={"code": error.code}) from None
    if isinstance(error, PlanningPreviewLoadNotReconciledError):
        raise HTTPException(status_code=409, detail={"code": error.code, "blocked_weeks": error.blocked_weeks}) from None
    if isinstance(error, TrainingPlanOverlapError):
        raise HTTPException(status_code=409, detail={
            "code": error.code,
            "existing_training_plan_id": str(error.existing_training_plan_id),
            "existing_start_date": error.existing_start_date.isoformat(),
            "existing_end_date": error.existing_end_date.isoformat(),
            "conflicts": error.conflicts,
        }) from None
    code = getattr(error, "code", "planning_preview_invalid")
    raise HTTPException(status_code=422, detail={"code": code}) from None


def _raise_lifecycle(error: Exception):
    if isinstance(error, TrainingPlanNotFoundError):
        raise HTTPException(status_code=404, detail={"code": error.code}) from None
    if isinstance(error, TrainingPlanActiveConflictError):
        raise HTTPException(status_code=409, detail={
            "code": error.code,
            "existing_training_plan_id": str(error.existing_training_plan_id),
            "existing_start_date": error.existing_start_date.isoformat(),
            "existing_end_date": error.existing_end_date.isoformat(),
        }) from None
    if isinstance(error, TrainingPlanInvalidTransitionError):
        raise HTTPException(status_code=409, detail={
            "code": error.code,
            "training_plan_id": str(error.training_plan_id),
            "current_status": error.current_status,
            "requested_action": error.requested_action,
        }) from None


def _source_engine(session, plan):
    row = plan.source_preview
    if row is None or row.athlete_profile_id != plan.athlete_profile_id or not row.artifact.get("engine"):
        return None
    return PlanningPreviewApplication(session).artifact(row).engine


def _brick_fields(engine, item):
    if engine and engine.bricks:
        for brick in engine.bricks:
            for part in brick.components:
                if ((item.description or "").endswith(f"; brick={brick.identity}/{part.order}")
                        and item.scheduled_date==brick.day and item.title==part.role and item.sport==part.sport):
                    return {"brick":dict(identity=brick.identity, order=part.order, total=brick.sessions,
                                         objective=brick.objective)}
    return {}


def _training_plan_response(session: Session, plan: TrainingPlan):
    engine = _source_engine(session,plan)
    goals = session.scalars(select(TrainingPlanGoal).where(TrainingPlanGoal.training_plan_id == plan.id).order_by(TrainingPlanGoal.competition_goal_id)).all()
    planned = session.scalars(select(PlannedTrainingSession).where(PlannedTrainingSession.training_plan_id == plan.id).order_by(PlannedTrainingSession.scheduled_date, PlannedTrainingSession.id)).all()
    workout_rows = session.scalars(select(StructuredWorkout).where(StructuredWorkout.planned_training_session_id.in_(tuple(item.id for item in planned)))).all() if planned else ()
    workouts = {item.planned_training_session_id: item for item in workout_rows}
    return {
        **({"engine":engine.model_dump(mode="json",exclude={"comparison","preferences"}),
            "preview_fingerprint":plan.source_preview.artifact_fingerprint} if engine else {}),
        "id": plan.id, "athlete_profile_id": plan.athlete_profile_id,
        "title": plan.title, "start_date": plan.start_date, "end_date": plan.end_date,
        "status": plan.status, "origin": plan.origin,
        "algorithm_version": plan.algorithm_version,
        "goals": [{"competition_goal_id": item.competition_goal_id, "relationship": item.relationship} for item in goals],
        "sessions": [{
            **_brick_fields(engine,item),
            "id": item.id, "scheduled_date": item.scheduled_date, "sport": item.sport,
            "title": item.title, "description": item.description,
            "planned_duration_seconds": item.planned_duration_seconds,
            "workout": workouts[item.id].definition if item.id in workouts else None,
        } for item in planned],
    }


@router.get("/options")
def planning_options(current: CurrentAthleteContext = Depends(generate), settings: Settings = Depends(get_settings)):
    return {"modes":modes(settings),"default_policy":configured_policy(settings)}


@router.post("", response_model=PlanningPreviewResponse, status_code=status.HTTP_201_CREATED)
def create_preview(payload: PlanningPreviewCreate, current: CurrentAthleteContext = Depends(generate), session: Session = Depends(get_db_session), settings: Settings = Depends(get_settings)):
    if payload.engine and payload.engine.mode not in modes(settings):
        raise HTTPException(status_code=403,detail={"code":"engine_not_authorized"})
    app = PlanningPreviewApplication(session)
    try:
        request = PlanningRequest(
            athlete_id=current.athlete_id, planning_date=payload.planning_date,
            timezone_name=current.athlete_profile.timezone, goal_ids=payload.goal_ids,
            start_date=payload.start_date, horizon_end_date=payload.horizon_end_date,
            preferences=payload.preferences, algorithm_version="0.8F.6",
            configuration_version="0.8F.6",
        )
        return _response(app, app.generate(request=request, user_id=current.user_id,choice=payload.engine,settings=settings))
    except (ValueError, ValidationError, PlanningPreviewBlockedError) as error:
        session.rollback()
        if str(error).startswith('FIXED_LONG_'):
            raise HTTPException(status_code=422,detail={'code':'fixed_long_unavailable'}) from None
        _raise(error)


@router.get("/{preview_id}", response_model=PlanningPreviewResponse)
def get_preview(preview_id: UUID, current: CurrentAthleteContext = Depends(read), session: Session = Depends(get_db_session)):
    app = PlanningPreviewApplication(session)
    try:
        return _response(app, app.get(preview_id=preview_id, athlete_id=current.athlete_id))
    except (PlanningPreviewNotFoundError, PlanningPreviewAthleteMismatchError, PlanningPreviewFingerprintMismatchError) as error:
        _raise(error)


@router.post("/{preview_id}/accept", response_model=TrainingPlanAcceptedResponse)
def accept_preview(preview_id: UUID, payload: PlanningPreviewAccept, current: CurrentAthleteContext = Depends(generate), session: Session = Depends(get_db_session), settings: Settings = Depends(get_settings)):
    try:
        plan = PlanningPreviewApplication(session).accept(
            preview_id=preview_id, athlete_id=current.athlete_id,
            user_id=current.user_id, role=current.role,
            expected_fingerprint=payload.expected_fingerprint,settings=settings,
            archive_conflicts=[c.model_dump() for c in payload.archive_conflicts] if payload.archive_conflicts is not None else None,
        )
        return TrainingPlanAcceptedResponse(training_plan_id=plan.id, preview_id=preview_id, status=plan.status)
    except (PlanningPreviewNotFoundError, PlanningPreviewAthleteMismatchError, PlanningPreviewFingerprintMismatchError, PlanningPreviewGoalInvalidError, TrainingPlanOverlapError, PlanningPreviewLoadNotReconciledError, PlanningConflictReviewChangedError) as error:
        _raise(error)


@router.get("/{preview_id}/conflicts")
def get_preview_conflicts(preview_id: UUID, current: CurrentAthleteContext = Depends(generate), session: Session = Depends(get_db_session)):
    try:
        return PlanningPreviewApplication(session).conflicts(preview_id=preview_id,athlete_id=current.athlete_id)
    except (PlanningPreviewNotFoundError,PlanningPreviewAthleteMismatchError,PlanningPreviewFingerprintMismatchError) as error:
        _raise(error)


@router.get("/{preview_id}/evaluation", response_model=PlanningEvaluationResponse)
def get_preview_evaluation(preview_id: UUID, week_start: date | None = None, availability_only: bool = False,
                          current: CurrentAthleteContext = Depends(read), session: Session = Depends(get_db_session),
                          settings: Settings = Depends(get_settings)):
    app=PlanningPreviewApplication(session)
    try:
        row=app.get(preview_id=preview_id,athlete_id=current.athlete_id)
    except (PlanningPreviewNotFoundError,PlanningPreviewAthleteMismatchError) as error:
        _raise(error)
    try:
        evidence = preview_evidence(session, row.id)
        recorded = (app.artifact(row).engine.volume if row.artifact.get("engine")
                    else stored_policy(row, evidence))
        policies = dict(server_policy=configured_policy(settings), stored_policy=recorded,
                        automatic_frequency=evidence.get("automatic_frequency") if evidence and recorded == "LEGACY" else None)
        if not settings.planning_evaluation_enabled:
            return {**policies,"status":"DISABLED","summary":None,"week":None,"message":"Evaluación observacional desactivada."}
        if availability_only:
            return {**policies,"status":"AVAILABLE","summary":None,"week":None,"message":"Evaluación informativa disponible."}
        artifact=app.artifact(row)
        if artifact.athlete_id!=current.athlete_id:
            raise PlanningPreviewAthleteMismatchError()
        history = None
        if settings.load_calibration_enabled and week_start and artifact.load_reconciliation:
            from app.application.load_calibration import history_for_preview
            history = history_for_preview(session, artifact, row.created_at)
        result = observe_preview(artifact,week_start,evidence=evidence,calibration_history=history)
        if settings.distribution_review_enabled and not artifact.engine and result.get("week") and recorded == "HYBRID_VOLUME_V5":
            report = (evidence or {}).get("distribution", {}).get(str(week_start))
            if report:
                result["week"]["distribution"] = report
            else:
                result["week"]["limitations"].append("Sin candidato de distribución registrado en esta vista previa.")
        return {**policies, **result}
    except PlanningPreviewAthleteMismatchError as error:
        _raise(error)
    except Exception as error:
        # Explicit development signal without payloads, athlete IDs or exception text.
        logging.getLogger(__name__).warning("preview_observation_failed type=%s",type(error).__name__)
        return {"status":"ERROR","summary":None,"week":None,"message":"No se ha podido obtener la evaluación. Puedes seguir revisando el calendario."}


@training_plans_router.get("/sessions")
def list_planned_training_sessions(start_date: date, end_date: date, current: CurrentAthleteContext = Depends(read), session: Session = Depends(get_db_session)):
    if end_date < start_date:
        raise HTTPException(status_code=422, detail={"code": "invalid_date_range"})
    rows = session.scalars(
        select(PlannedTrainingSession)
        .join(TrainingPlan, TrainingPlan.id == PlannedTrainingSession.training_plan_id)
        .where(
            TrainingPlan.athlete_profile_id == current.athlete_id,
            TrainingPlan.status.in_(VISIBLE_TRAINING_PLAN_STATUSES),
            PlannedTrainingSession.scheduled_date >= start_date,
            PlannedTrainingSession.scheduled_date <= end_date,
        )
        .order_by(PlannedTrainingSession.scheduled_date, PlannedTrainingSession.id)
    ).all()
    workout_rows = session.scalars(select(StructuredWorkout).where(StructuredWorkout.planned_training_session_id.in_(tuple(item.id for item in rows)))).all() if rows else ()
    workouts = {item.planned_training_session_id: item for item in workout_rows}
    plan_ids = {i.training_plan_id for i in rows if "; brick=" in (i.description or "")}
    engines = {p.id:_source_engine(session,p) for p in session.scalars(
        select(TrainingPlan).where(TrainingPlan.id.in_(plan_ids),TrainingPlan.athlete_profile_id==current.athlete_id)
    )} if plan_ids else {}
    return [{
        **_brick_fields(engines.get(item.training_plan_id),item),
        "id": item.id, "scheduled_date": item.scheduled_date, "sport": item.sport,
        "title": item.title, "description": item.description,
        "planned_duration_seconds": item.planned_duration_seconds,
        "workout": workouts[item.id].definition if item.id in workouts else None,
    } for item in rows]


@training_plans_router.get("/{plan_id}")
def get_training_plan(plan_id: UUID, current: CurrentAthleteContext = Depends(read), session: Session = Depends(get_db_session)):
    plan = session.scalar(select(TrainingPlan).where(TrainingPlan.id == plan_id, TrainingPlan.athlete_profile_id == current.athlete_id))
    if plan is None:
        raise HTTPException(status_code=404, detail={"code": "training_plan_not_found"})
    return _training_plan_response(session, plan)


def _transition_training_plan(plan_id: UUID, action: str, current: CurrentAthleteContext, session: Session):
    try:
        plan = TrainingPlanLifecycleApplication(session).transition(
            plan_id=plan_id, athlete_id=current.athlete_id, action=action,
        )
        return _training_plan_response(session, plan)
    except (TrainingPlanNotFoundError, TrainingPlanInvalidTransitionError, TrainingPlanActiveConflictError) as error:
        _raise_lifecycle(error)


@training_plans_router.post("/{plan_id}/activate")
def activate_training_plan(plan_id: UUID, current: CurrentAthleteContext = Depends(generate), session: Session = Depends(get_db_session)):
    return _transition_training_plan(plan_id, "activate", current, session)


@training_plans_router.post("/{plan_id}/complete")
def complete_training_plan(plan_id: UUID, current: CurrentAthleteContext = Depends(generate), session: Session = Depends(get_db_session)):
    return _transition_training_plan(plan_id, "complete", current, session)


@training_plans_router.post("/{plan_id}/archive")
def archive_training_plan(plan_id: UUID, current: CurrentAthleteContext = Depends(generate), session: Session = Depends(get_db_session)):
    return _transition_training_plan(plan_id, "archive", current, session)


@training_plans_router.post("/{plan_id}/restore")
def restore_training_plan(plan_id: UUID, current: CurrentAthleteContext = Depends(generate), session: Session = Depends(get_db_session)):
    return _transition_training_plan(plan_id, "restore", current, session)
