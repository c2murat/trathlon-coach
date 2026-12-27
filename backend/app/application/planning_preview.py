from __future__ import annotations

from datetime import datetime, timezone
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.planning_context import PlanningContextAssembler
from app.core.settings import get_settings
from app.domains.planning.hybrid_volume import HybridVolumeConfig, summarize_history
from app.application.execution_proposals import ExecutionAdaptationProposalAssembler
from app.db.models import (
    AthleteProfile,
    CompetitionGoal, PlannedTrainingSession, StructuredWorkout, TrainingPlan,
    TrainingPlanGoal, TrainingPlanPreview,
)
from app.domains.planning.contracts import PlanningRequest
from app.domains.planning.preview import TrainingPlanPreviewArtifact, build_preview_artifact
from app.domains.planning.season_structure import SeasonStructureBuilder, SeasonStructureConfig
from app.domains.planning.session_planning import SessionPlanningConfig, SessionType
from app.domains.planning.weekly_budget import WeeklyBudgetConfig, build_weekly_budget_plan
from app.domains.planning.workout_builder import WorkoutBuilderConfig, build_structured_workout, structured_workout_payload
from app.domains.planning.numeric_adaptation import resolve_numeric_adaptations
from app.domains.planning.planning_adaptation import normalize_numeric_planning_adaptation, with_planning_adaptation
from app.domains.planning.weekly_intent import build_session_plan_with_intent, PlanningIntentShadowReport
from app.domains.planning.intent_workouts import IntentWorkoutBuild
from app.domains.planning.volume_intent import VolumeShadowBuild, VolumeShadowReport
from app.domains.planning.strength_intent import build_strength_shadow, StructuredStrengthShadowReport
from app.domains.planning.strength_timing import build_strength_timing_shadow, StrengthTimingShadowReport
from app.domains.planning.strength_timing_policy import build_strength_temporal_policy_shadow, StrengthTemporalPolicyReport
from app.domains.planning.calendar_search_diagnostics import capture_calendar_search, CalendarSearchReport


logger = logging.getLogger(__name__)


def refresh_generated_preview_warnings(plan, context, config):
    """Normalize legacy date diagnostics on NEW previews, never stored rows.

    Explicit intent already applies this same policy on final dates. Reuse it
    for the legacy application route without changing the historical kernel.
    """
    if context.preferences.target_sessions_per_week is not None:
        return plan
    from app.domains.planning.weekly_distribution import refresh_explicit_date_warnings
    weeks = tuple(refresh_explicit_date_warnings(w, context, config) for w in plan.weeks)
    warnings = {(w.code, str(w.context)):w for week in weeks for w in week.warnings}
    return plan.model_copy(update={"weeks":weeks,"warnings":tuple(sorted(warnings.values(),key=lambda w:(w.code,str(w.context))))})


class PlanningPreviewError(ValueError):
    code = "planning_preview_error"


class PlanningPreviewNotFoundError(PlanningPreviewError): code = "planning_preview_not_found"
class PlanningPreviewAthleteMismatchError(PlanningPreviewError): code = "planning_preview_athlete_mismatch"
class PlanningPreviewFingerprintMismatchError(PlanningPreviewError): code = "preview_fingerprint_mismatch"
class PlanningPreviewGoalInvalidError(PlanningPreviewError): code = "planning_preview_goal_invalid"
class PlanningPreviewLoadNotReconciledError(PlanningPreviewError):
    code = "planning_preview_load_not_reconciled"

    def __init__(self, reconciliation):
        self.blocked_weeks = tuple(str(w.week_start) for w in reconciliation.weeks if w.acceptance_blocked)
        super().__init__(self.code)


class PlanningPreviewBlockedError(PlanningPreviewError): code = "planning_preview_blocked"
class PlanningConflictReviewChangedError(PlanningPreviewError): code = "planning_conflict_review_changed"


VISIBLE_TRAINING_PLAN_STATUSES = ("draft", "active")
SESSION_PLANNING_VERSION = "0.8F.9"
WORKOUT_BUILDER_VERSION = "0.8F.9"
PREVIEW_ARTIFACT_VERSION = "0.8F.9"


class TrainingPlanOverlapError(PlanningPreviewError):
    code = "training_plan_overlap"

    def __init__(self, plan: TrainingPlan, conflicts=()):
        self.existing_training_plan_id = plan.id
        self.existing_start_date = plan.start_date
        self.existing_end_date = plan.end_date
        self.conflicts = conflicts
        super().__init__(self.code)


def persistence_goal_role(season_role: str) -> str:
    """Adapt the richer season role to the historical persistence contract."""
    return "primary" if season_role == "primary" else "supporting"


class PlanningPreviewApplication:
    def __init__(self, session: Session):
        self.session = session
        # Ephemeral diagnostics, deliberately outside artifact/persistence/identity.
        self.shadow_report: PlanningIntentShadowReport | None = None
        self.volume_shadow_report: VolumeShadowReport | None = None
        self.strength_shadow_report: StructuredStrengthShadowReport | None = None
        self.strength_timing_shadow_report: StrengthTimingShadowReport | None = None
        self.strength_temporal_policy_report: StrengthTemporalPolicyReport | None = None
        self.calendar_search_report: CalendarSearchReport | None = None

    def generate(self, *, request: PlanningRequest, user_id: UUID, choice=None, settings=None) -> TrainingPlanPreview:
        self.shadow_report = None
        self.volume_shadow_report = None
        self.strength_shadow_report = None
        self.strength_timing_shadow_report = None
        self.strength_temporal_policy_report = None
        self.calendar_search_report = None
        config = SessionPlanningConfig(version=SESSION_PLANNING_VERSION, algorithm_version=SESSION_PLANNING_VERSION)
        history = []
        settings = settings or get_settings()
        if choice:
            from app.application.controlled_planning import modes
            if choice.mode not in modes(settings):
                raise ValueError("ENGINE_NOT_AUTHORIZED")
            settings = settings.model_copy(update={"hybrid_volume_enabled":choice.mode!="classic",
                                                    "hybrid_volume_policy":"recovery"})
        hybrid = settings.hybrid_volume_enabled
        options = {"history_observer": history.extend} if hybrid else {}
        if hybrid and settings.hybrid_volume_policy in {"multi", "continuity", "progressive", "recovery"}:
            options["extended_history"] = True
        context = PlanningContextAssembler(
            self.session,
            training_load_algorithm_version="0.7b.1",
            load_aggregation_algorithm_version="0.7c.1",
            manual_strength_algorithm_version="0.7e.1",
            training_status_algorithm_version="0.7f.1",
        ).assemble(request, include_capability=True, **options)
        if hybrid and (context.preferences.target_sessions_per_week is not None or settings.hybrid_volume_policy == "recovery"):
            config = HybridVolumeConfig(**config.model_dump(), athlete_id=request.athlete_id,
                as_of=request.planning_date, profiles=summarize_history(history, request.planning_date))
            if settings.hybrid_volume_policy in {"multi", "continuity", "progressive", "recovery"}:
                from app.domains.planning.multi_volume import with_horizons
                config = with_horizons(config, history, continuity=settings.hybrid_volume_policy == "continuity",
                                       progressive=settings.hybrid_volume_policy == "progressive",
                                       recovery=settings.hybrid_volume_policy == "recovery")
                if settings.hybrid_volume_policy == "recovery":
                    from datetime import timedelta
                    from sqlalchemy import select as select_goal
                    from app.db.models import CompetitionGoal
                    from app.domains.planning.recovery import window
                    rules = SeasonStructureConfig(version="V5", algorithm_version="V5")
                    past = self.session.scalars(select_goal(CompetitionGoal).where(
                        CompetitionGoal.athlete_profile_id == request.athlete_id,
                        CompetitionGoal.status.in_(("active", "completed")),
                        CompetitionGoal.event_date >= request.start_date - timedelta(days=rules.recovery_days_a),
                        CompetitionGoal.event_date < request.start_date,
                    ).order_by(CompetitionGoal.event_date, CompetitionGoal.id))
                    config = config.model_copy(update={"protection": tuple(
                        day for goal in past for day in window(context, goal, rules.recovery_days(goal.priority), config, history))})
        if choice:
            from app.domains.planning.engine_choice import FixedClassic, FixedV5
            locks = choice.locks(context.preferences)
            if locks:
                cls = FixedV5 if hybrid else FixedClassic
                config = cls(**dict(config), fixed_days=locks)
        proposals = ExecutionAdaptationProposalAssembler(self.session).assemble(
            athlete_profile_id=request.athlete_id,
            as_of_date=request.planning_date,
        )
        workout_config = WorkoutBuilderConfig(version=WORKOUT_BUILDER_VERSION, algorithm_version=WORKOUT_BUILDER_VERSION)

        def planning_outputs(current_context):
            current_season = SeasonStructureBuilder(SeasonStructureConfig(version="0.8F.3", algorithm_version="0.8F.3")).build(current_context)
            if any(warning.blocking for warning in current_season.warnings):
                raise PlanningPreviewBlockedError()
            current_budgets = build_weekly_budget_plan(current_context, current_season, WeeklyBudgetConfig(version="0.8F.4", algorithm_version="0.8F.4"))
            content = IntentWorkoutBuild(current_context, workout_config)
            volume = VolumeShadowBuild(current_context, SessionPlanningConfig(version=SESSION_PLANNING_VERSION, algorithm_version=SESSION_PLANNING_VERSION))

            def prepare(intent, prescriptions):
                volume.prepare(intent, prescriptions)
                content.prepare(intent, prescriptions)

            with capture_calendar_search(boundary_context="GENERATED_CALENDAR_SNAPSHOT") as calendar_diagnostics:
                current_plan, current_shadow, current_structure = build_session_plan_with_intent(current_context, current_season, current_budgets, config, workout_observer=prepare, coherent_volume=True)
            current_plan = refresh_generated_preview_warnings(current_plan, current_context,
                SessionPlanningConfig(version=SESSION_PLANNING_VERSION, algorithm_version=SESSION_PLANNING_VERSION))
            current_prescriptions = tuple(item for week in current_plan.weeks for item in week.sessions)
            if current_structure is not None:
                current_drafts = content.finish(current_plan, current_structure)
                current_structure = content.annotate(current_structure)
            else:
                current_drafts = tuple(build_structured_workout(current_context, item, workout_config) for item in current_prescriptions)
            self._content = content
            self._intent_drafts = content.drafts if current_structure is not None else None
            return current_season, current_budgets, current_plan, current_prescriptions, current_drafts, current_shadow, current_structure, volume, tuple(calendar_diagnostics)

        season, budgets, session_plan, prescriptions, drafts, shadow, structure, volume, calendar_diagnostics = planning_outputs(context)
        resolutions = resolve_numeric_adaptations(
            proposals=proposals,
            context=context,
            prescriptions=prescriptions,
            drafts=drafts,
        )
        planning_input = normalize_numeric_planning_adaptation(resolutions).planning_input
        if planning_input is not None:
            context = with_planning_adaptation(context, planning_input)
            season, budgets, session_plan, prescriptions, drafts, shadow, structure, volume, calendar_diagnostics = planning_outputs(context)
        # Publish only the final pass; numeric adaptation may have rebuilt inputs.
        self.shadow_report = shadow
        logger.debug("weekly_planning_intent_shadow", extra={"weekly_planning_shadow": shadow.model_dump(mode="json")})
        roles = {item.goal_id: item.role for item in season.goals}
        artifact_goals = tuple(goal.model_copy(update={"role": roles[goal.competition_goal_id]}) for goal in context.goals)
        artifact = build_preview_artifact(
            athlete_id=request.athlete_id, timezone_name=request.timezone_name,
            context_fingerprint_value=context.fingerprint, season=season, budgets=budgets,
            session_plan=session_plan, goals=artifact_goals, workout_drafts=drafts,
            algorithm_version=PREVIEW_ARTIFACT_VERSION, configuration_version=PREVIEW_ARTIFACT_VERSION,
            structural_planning=structure,
        )
        if choice:
            from app.application.controlled_planning import select_engine
            if structure and any(u.session.role in locks for w in structure.weeks for u in w.unplaced):
                raise ValueError("FIXED_LONG_UNPLACED")
            artifact, shadow = select_engine(artifact,context,config,shadow,self._content,choice)
            session_plan = artifact.session_plan
            drafts = tuple(pair.workout for pair in artifact.sessions)
            self.shadow_report = shadow
        if structure is not None:
            self.volume_shadow_report = volume.finish(session_plan, shadow, drafts, artifact.load_reconciliation)
        self.strength_shadow_report = build_strength_shadow(context, artifact,
            SessionPlanningConfig(version=SESSION_PLANNING_VERSION, algorithm_version=SESSION_PLANNING_VERSION))
        self.strength_timing_shadow_report = build_strength_timing_shadow(context, artifact)
        self.strength_temporal_policy_report = build_strength_temporal_policy_shadow(context, artifact)
        self.calendar_search_report = CalendarSearchReport(
            athlete_id=request.athlete_id, context_fingerprint=context.fingerprint,
            plan_fingerprint=session_plan.fingerprint,
            final_training_sessions=sum(s.discipline != "competition" for w in session_plan.weeks for s in w.sessions),
            final_unplaced_sessions=sum(len(w.unplaced) for w in structure.weeks) if structure is not None else None,
            attempts=calendar_diagnostics,
        )
        row = TrainingPlanPreview(
            athlete_profile_id=request.athlete_id, created_by_user_id=user_id,
            status="pending", artifact=artifact.model_dump(mode="json", exclude_none=True),
            artifact_fingerprint=artifact.fingerprint,
            algorithm_version=artifact.algorithm_version,
            configuration_version=artifact.configuration_version,
        )
        self.session.add(row)
        self.session.flush()
        # Optional evidence never changes the artifact or acceptance, and older
        # installations remain usable until the additive migration is applied.
        from app.application.planning_observation_storage import table_available
        from app.application.preview_evaluation import capture_preview_evidence, configured_policy
        from app.db.models import PlanningPreviewEvidence
        if table_available(self.session, PlanningPreviewEvidence):
            try:
                with self.session.begin_nested():
                    payload = capture_preview_evidence(artifact, shadow, self._intent_drafts,
                        policy=configured_policy(settings) if isinstance(config, HybridVolumeConfig) else "LEGACY",
                        automatic=context.preferences.target_sessions_per_week is None)
                    if settings.distribution_review_enabled and payload["policy"] == "HYBRID_VOLUME_V5" and not choice:
                        try:
                            from app.application.preview_evaluation import capture_distribution
                            payload = capture_distribution(artifact, context, config, shadow, payload)
                        except Exception as error:
                            logger.warning("distribution_review_unavailable type=%s", type(error).__name__)
                    self.session.add(PlanningPreviewEvidence(preview_id=row.id,payload=payload))
                    self.session.flush()
            except Exception as error:
                logger.warning("preview_evidence_capture_failed type=%s",type(error).__name__)
        self.session.commit()
        self.session.refresh(row)
        return row

    def get(self, *, preview_id: UUID, athlete_id: UUID) -> TrainingPlanPreview:
        row = self.session.get(TrainingPlanPreview, preview_id)
        if row is None:
            raise PlanningPreviewNotFoundError()
        if row.athlete_profile_id != athlete_id:
            raise PlanningPreviewAthleteMismatchError()
        return row

    def artifact(self, row: TrainingPlanPreview) -> TrainingPlanPreviewArtifact:
        try:
            artifact = TrainingPlanPreviewArtifact.model_validate(row.artifact)
        except ValueError as error:
            if isinstance(row.artifact, dict) and "engine" in row.artifact:
                raise PlanningPreviewFingerprintMismatchError() from error
            raise
        if artifact.fingerprint != row.artifact_fingerprint:
            raise PlanningPreviewFingerprintMismatchError()
        reconstructed = build_preview_artifact(
            athlete_id=artifact.athlete_id, timezone_name=artifact.timezone_name,
            context_fingerprint_value=artifact.context_fingerprint,
            season=artifact.season_structure, budgets=artifact.weekly_budget_plan,
            session_plan=artifact.session_plan, goals=artifact.goals,
            workout_drafts=tuple(item.workout for item in artifact.sessions),
            algorithm_version=artifact.algorithm_version,
            configuration_version=artifact.configuration_version,
            structural_planning=artifact.structural_planning, engine=artifact.engine,
        )
        if artifact.engine:
            from app.domains.planning.engine_choice import verify_receipt
            try:
                if artifact.engine.effective == "optimized":
                    from app.application.controlled_planning import eligibility
                    if eligibility(artifact.engine.comparison):
                        raise PlanningPreviewFingerprintMismatchError()
                verify_receipt(artifact)
            except (ValueError, KeyError, TypeError) as error:
                raise PlanningPreviewFingerprintMismatchError() from error
            if (artifact.athlete_id,artifact.algorithm_version,artifact.configuration_version) != (
                    row.athlete_profile_id,row.algorithm_version,row.configuration_version):
                raise PlanningPreviewFingerprintMismatchError()
        if artifact.fingerprint != reconstructed.fingerprint:
            raise PlanningPreviewFingerprintMismatchError()
        # Recompute diagnostics from the fingerprint-verified prescription; do not
        # trust stale metadata stored with a preview. No persistence is changed.
        return artifact.model_copy(update={"load_reconciliation": reconstructed.load_reconciliation})

    def conflicts(self, *, preview_id, athlete_id):
        from app.application.training_plan_lifecycle import TrainingPlanLifecycleApplication
        row = self.get(preview_id=preview_id, athlete_id=athlete_id)
        artifact = self.artifact(row)
        lifecycle = TrainingPlanLifecycleApplication(self.session)
        return {"preview_id":str(row.id), "fingerprint":artifact.fingerprint, "status":row.status,
            "partial_replacement_supported":False,
            "conflicts":[lifecycle.conflict_details(p,artifact.plan_start,artifact.plan_end)
                for p in lifecycle.overlapping(athlete_id,artifact.plan_start,artifact.plan_end)] if row.status == "pending" else []}

    def accept(self, *, preview_id: UUID, athlete_id: UUID, user_id: UUID, role: str, expected_fingerprint: str | None = None, fail_after_sessions: int | None = None, archive_conflicts=None, settings=None) -> TrainingPlan:
        try:
            from app.application.training_plan_lifecycle import TrainingPlanLifecycleApplication
            # One lock order for accept, lifecycle and rescheduling: athlete first.
            locked_athlete = self.session.scalar(select(AthleteProfile).where(
                AthleteProfile.id == athlete_id).with_for_update().execution_options(populate_existing=True))
            if locked_athlete is None:
                raise PlanningPreviewAthleteMismatchError()
            persisted_role = role if role in {"owner", "athlete", "coach"} else None
            row = self.session.scalar(select(TrainingPlanPreview).where(TrainingPlanPreview.id == preview_id).with_for_update().execution_options(populate_existing=True))
            if row is None:
                raise PlanningPreviewNotFoundError()
            if row.athlete_profile_id != athlete_id:
                raise PlanningPreviewAthleteMismatchError()
            if expected_fingerprint is not None and expected_fingerprint != row.artifact_fingerprint:
                raise PlanningPreviewFingerprintMismatchError()
            if row.status == "accepted":
                plan = self.session.scalar(select(TrainingPlan).where(TrainingPlan.source_preview_id == row.id))
                if plan is None or plan.athlete_profile_id != athlete_id:
                    raise PlanningPreviewGoalInvalidError()
                return plan
            if row.status != "pending":
                raise PlanningConflictReviewChangedError()
            artifact = self.artifact(row)
            if artifact.engine:
                from app.application.controlled_planning import modes
                if expected_fingerprint is None:
                    raise PlanningPreviewFingerprintMismatchError()
                if artifact.engine.effective not in modes(settings or get_settings()):
                    raise PlanningConflictReviewChangedError()
            goal_ids = tuple(item.competition_goal_id for item in artifact.goals)
            goals = tuple(self.session.scalars(select(CompetitionGoal).where(CompetitionGoal.id.in_(goal_ids)).order_by(CompetitionGoal.id)).all())
            if len(goals) != len(goal_ids) or any(item.athlete_profile_id != athlete_id or item.status != "active" for item in goals):
                raise PlanningPreviewGoalInvalidError()
            if artifact.engine:
                saved = {g.competition_goal_id:g for g in artifact.goals}
                if any((g.event_date,g.priority,g.event_category,g.event_format,g.timezone) != (
                       saved[g.id].event_date,saved[g.id].priority,saved[g.id].category,
                       saved[g.id].event_format,saved[g.id].timezone_name)
                       for g in goals):
                    raise PlanningConflictReviewChangedError()
                def legs(goal):
                    return [(s.position,s.sport,s.distance_m) for s in goal.segments]
                if any(legs(g)!=legs(saved[g.id]) for g in goals):
                    raise PlanningConflictReviewChangedError()
            # Serialize accept operations for this athlete. PostgreSQL holds this
            # row lock until commit/rollback, so a concurrent accept cannot pass
            # the overlap check using a stale view of the athlete's plans.
            lifecycle = TrainingPlanLifecycleApplication(self.session)
            overlaps = lifecycle.overlapping(athlete_id, artifact.plan_start, artifact.plan_end)
            details = [lifecycle.conflict_details(p, artifact.plan_start, artifact.plan_end) for p in overlaps]
            if archive_conflicts is None:
                if overlaps:
                    raise TrainingPlanOverlapError(overlaps[0], details)
            else:
                requested = {str(c['plan_id']):c for c in archive_conflicts}
                if (expected_fingerprint is None or len(requested) != len(archive_conflicts)
                    or set(requested) != {str(p.id) for p in overlaps}):
                    raise PlanningConflictReviewChangedError()
                for detail in details:
                    confirmation = requested[detail['plan_id']]
                    if (confirmation.get('review_token') != detail['review_token']
                        or confirmation.get('acknowledge_full_archive') is not True
                        or ((detail['sessions_before'] or detail['sessions_after'])
                            and confirmation.get('acknowledge_outside_horizon') is not True)):
                        raise PlanningConflictReviewChangedError()
            if artifact.load_reconciliation is not None and artifact.load_reconciliation.acceptance_blocked:
                raise PlanningPreviewLoadNotReconciledError(artifact.load_reconciliation)
            for previous in overlaps:
                lifecycle.stage_archive(previous)
            self.session.flush()
            if lifecycle.overlapping(athlete_id, artifact.plan_start, artifact.plan_end):
                raise PlanningConflictReviewChangedError()
            plan = TrainingPlan(
                athlete_profile_id=athlete_id,
                title=f"Generated training plan {artifact.plan_start.isoformat()}–{artifact.plan_end.isoformat()}",
                start_date=artifact.plan_start, end_date=artifact.plan_end,
                status="draft", origin="ai", created_by_user_id=None,
                created_via_role=persisted_role, algorithm_version=artifact.algorithm_version,
                source_preview_id=row.id,
            )
            self.session.add(plan); self.session.flush()
            current_goals = {item.id: item for item in goals}
            season_goals = {item.goal_id: item for item in artifact.season_structure.goals}
            for goal_id in goal_ids:
                relationship = season_goals[goal_id].role
                self.session.add(TrainingPlanGoal(training_plan_id=plan.id, competition_goal_id=current_goals[goal_id].id, relationship=persistence_goal_role(relationship)))
            created = 0
            references = {(b.day,p.role):f"; brick={b.identity}/{p.order}"
                          for b in (artifact.engine.bricks if artifact.engine else ()) for p in b.components}
            for item in artifact.sessions:
                prescription = item.prescription
                if prescription.session_type is SessionType.COMPETITION:
                    continue
                planned = PlannedTrainingSession(
                    athlete_profile_id=athlete_id, training_plan_id=plan.id,
                    scheduled_date=prescription.date, timezone=artifact.timezone_name,
                    sport=prescription.discipline, title=prescription.session_type.value,
                    description=f"purpose={prescription.purpose.value}; target_load={prescription.target_load}" + references.get((prescription.date,prescription.session_type.value),""),
                    planned_duration_seconds=prescription.target_duration_minutes * 60 if prescription.target_duration_minutes else None,
                    status="planned", origin="ai", created_by_user_id=None,
                    created_via_role=persisted_role, algorithm_version=item.workout.algorithm_version,
                )
                self.session.add(planned); self.session.flush(); created += 1
                if item.workout.buildable and item.workout.definition is not None:
                    payload = structured_workout_payload(item.workout.definition)
                    self.session.add(StructuredWorkout(planned_training_session_id=planned.id, schema_version=1, definition=payload))
                if fail_after_sessions is not None and created >= fail_after_sessions:
                    raise RuntimeError("injected_accept_failure")
            row.status = "accepted"
            row.accepted_by_user_id = user_id
            row.accepted_at = datetime.now(timezone.utc)
            self.session.commit()
            return plan
        except Exception:
            self.session.rollback()
            raise
