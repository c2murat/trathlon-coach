"""Minimum observational handoff. No imports from this module on effective paths.

References bind exact supplied snapshots, not the authenticity of external data.
Only scalar summaries and immutable references escape; existing models may
contain mutable dictionaries despite their frozen outer model.
"""
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.domains.planning.contracts import FrozenModel, context_fingerprint
from app.domains.planning.preview import TrainingPlanPreviewArtifact
from app.domains.planning.weekly_intent import PlanningIntentShadowReport
from app.domains.planning.volume_intent import VolumeShadowReport
from app.domains.planning.workout_builder import StructuredWorkoutDraft, structured_workout_payload
from app.domains.planning.calendar_search_diagnostics import CalendarSearchReport
from app.domains.planning.calendar_candidate_validation import CalendarCandidateValidation
from app.domains.planning.session_planning import WeeklySessionPlan
from app.domains.planning.strength_timing_policy import StrengthTemporalPolicyReport

VERSION = "0.8G.2E.1-unified-evaluation-shadow-7.1"


class SourceReference(FrozenModel):
    source: str
    snapshot: str
    path: str


class EvaluationDatum(FrozenModel):
    name: str
    semantic: Literal["TARGET", "PRESCRIPTION", "ESTIMATE", "PLANNING_RESULT", "OBSERVED", "DERIVED"]
    unit: Literal["sessions", "minutes", "load_units"]
    state: Literal["KNOWN", "UNKNOWN", "NOT_APPLICABLE"]
    value: Decimal | int | None
    source: SourceReference | None
    coverage: str | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def unknown_is_not_zero(self):
        if (self.state == "KNOWN") != (self.value is not None):
            raise ValueError("EVALUATION_VALUE_STATE")
        if self.state == "KNOWN" and self.source is None:
            raise ValueError("KNOWN_VALUE_REQUIRES_SOURCE")
        if self.state != "KNOWN" and not self.reason:
            raise ValueError("ABSENCE_REQUIRES_REASON")
        if isinstance(self.value, Decimal) and not self.value.is_finite():
            raise ValueError("NON_FINITE_EVALUATION_VALUE")
        return self


class BuiltIntentWorkout(FrozenModel):
    intent_id: str
    workout: StructuredWorkoutDraft


class IntentBuildSnapshot(FrozenModel):
    """Optional caller-captured inventory; complete means omissions are known.

    Capture from IntentWorkoutBuild before it goes out of scope. An aggregate
    generated_workout_count alone cannot provide these session-level bindings.
    """
    athlete_id: UUID
    context_fingerprint: str
    week_start: date
    intent_snapshot: str
    complete: bool
    records: tuple[BuiltIntentWorkout, ...]


class EvaluatedSession(FrozenModel):
    reference: str
    intent_id: str | None
    result_index: int | None
    construction: Literal["BUILT", "NOT_BUILT", "UNKNOWN", "NOT_APPLICABLE"]
    placement: Literal["ASSIGNED", "UNASSIGNED", "UNKNOWN"]
    workout: SourceReference | None
    provenance: str
    reason: str | None = None


class ExistingEvaluation(FrozenModel):
    name: str
    state: Literal["REFERENCED", "NOT_EVALUABLE", "DEFERRED"]
    sources: tuple[SourceReference, ...] = ()
    reason: str | None = None


class EvaluationIdentity(FrozenModel):
    athlete_id: UUID
    context_fingerprint: str
    week_start: date
    week_end: date
    route: str = Field(min_length=1)
    calendar: Literal["EFFECTIVE", "EXPERIMENTAL_REFERENCE", "EXPERIMENTAL_CANDIDATE"]
    artifact_fingerprint: str
    artifact_snapshot: str
    result_snapshot: str
    intent_snapshot: str | None


class UnifiedWeekEvaluation(FrozenModel):
    version: str = VERSION
    mode: Literal["SHADOW_NO_DECISION_EFFECT"] = "SHADOW_NO_DECISION_EFFECT"
    identity: EvaluationIdentity
    sources: tuple[SourceReference, ...]
    quantities: tuple[EvaluationDatum, ...]
    sessions: tuple[EvaluatedSession, ...]
    evaluations: tuple[ExistingEvaluation, ...]
    missing: tuple[str, ...]
    limitations: tuple[str, ...]
    activation_authorized: Literal[False] = False
    fingerprint: str


def _one(rows, predicate, code):
    matches = [r for r in rows if predicate(r)]
    if len(matches) != 1:
        raise ValueError(code)
    return matches[0]


def _intent_key(s):
    return s.sport, s.role, s.target_duration_minutes, s.allocated_load, s.key_session, s.related_goal_ids


def _prescription_key(s):
    return s.discipline, s.session_type.value, s.target_duration_minutes, s.target_load, s.key_session, s.related_goal_ids


def _content(workout):
    return structured_workout_payload(workout.definition) if workout.definition is not None else None


def assemble_week_evaluation(
    artifact: TrainingPlanPreviewArtifact, week_start: date, *, route: str,
    intent_shadow: PlanningIntentShadowReport | None = None,
    volume: VolumeShadowReport | None = None,
    volume_result_snapshot: str | None = None,
    search: CalendarSearchReport | None = None,
    strength_timing: StrengthTemporalPolicyReport | None = None,
    built: IntentBuildSnapshot | None = None,
    calendar: Literal["EFFECTIVE", "EXPERIMENTAL_REFERENCE", "EXPERIMENTAL_CANDIDATE"] = "EFFECTIVE",
    candidate: WeeklySessionPlan | None = None,
    calendar_validation: CalendarCandidateValidation | None = None,
) -> UnifiedWeekEvaluation:
    """Reference calculated evidence; never invoke a builder, search or estimator.

    Candidate prescriptions do not carry candidate workouts/load reconciliation.
    Baseline-only evidence is therefore deliberately unavailable for that result.
    This increment does not manufacture those missing candidate sources.
    """
    baseline = _one(artifact.session_plan.weeks, lambda w: w.week_start == week_start, "EVALUATION_WEEK_SCOPE")
    if artifact.session_plan.context_fingerprint != artifact.context_fingerprint:
        raise ValueError("PLAN_CONTEXT_MISMATCH")
    experimental = calendar == "EXPERIMENTAL_CANDIDATE"
    if experimental != (candidate is not None):
        raise ValueError("CANDIDATE_ROLE_MISMATCH")
    week = candidate if experimental else baseline
    if (week.week_start, week.week_end) != (baseline.week_start, baseline.week_end):
        raise ValueError("CANDIDATE_WEEK_MISMATCH")
    if any(not week.week_start <= s.date <= week.week_end for s in week.sessions):
        raise ValueError("SESSION_OUTSIDE_EVALUATION_WEEK")
    if calendar != "EFFECTIVE" and calendar_validation is None:
        raise ValueError("EXPERIMENTAL_CALENDAR_REQUIRES_BINDING")
    if calendar_validation is not None:
        c = calendar_validation
        if ((c.athlete_id, c.context_fingerprint, c.week_start) !=
                (artifact.athlete_id, artifact.context_fingerprint, week_start)
                or c.reference_fingerprint != context_fingerprint(baseline.model_dump(mode="json"))
                or (experimental and c.candidate_fingerprint != context_fingerprint(week.model_dump(mode="json")))):
            raise ValueError("CALENDAR_EVALUATION_BINDING_MISMATCH")
        if calendar == "EFFECTIVE":
            raise ValueError("EXPERIMENTAL_EVIDENCE_IS_NOT_EFFECTIVE_CALENDAR")

    references = []
    digests = {}
    def ref(name, obj, path="$"):
        key = id(obj)  # Local hash memo only; never part of diagnostic identity.
        if key not in digests:
            digests[key] = context_fingerprint(obj)
        r = SourceReference(source=name, snapshot=digests[key], path=path)
        if r not in references:
            references.append(r)
        return r

    artifact_ref = ref("artifact", artifact)
    week_ref = ref("result_week", week)
    limitations = ["NO_GLOBAL_COMPLIANCE_OR_OPTIMALITY_CLAIM", "NO_OBSERVED_ACTIVITY_INPUT",
                   "REFERENCES_BIND_SUPPLIED_SNAPSHOTS_NOT_EXTERNAL_AUTHENTICITY"]
    intent = comparison = structural = None
    if artifact.structural_planning is not None:
        report = artifact.structural_planning
        if (report.athlete_id, report.context_fingerprint) != (artifact.athlete_id, artifact.context_fingerprint):
            raise ValueError("STRUCTURAL_SCOPE_MISMATCH")
        structural = _one(report.weeks, lambda r: r.intent.week_start == week_start, "STRUCTURAL_WEEK_SCOPE")
        intent = structural.intent
    if intent_shadow is not None:
        if (intent_shadow.athlete_id, intent_shadow.context_fingerprint, intent_shadow.plan_fingerprint) != (
                artifact.athlete_id, artifact.context_fingerprint, artifact.session_plan.fingerprint):
            raise ValueError("INTENT_REPORT_SCOPE_MISMATCH")
        shadow = _one(intent_shadow.weeks, lambda r: r.intent.week_start == week_start, "INTENT_WEEK_SCOPE")
        if intent is not None and shadow.intent != intent:
            raise ValueError("CONTRADICTORY_INTENT_SNAPSHOTS")
        intent = shadow.intent
        comparison = shadow.comparison if not experimental else None
        if comparison is not None:
            from collections import Counter
            actual = Counter((s.date, s.discipline, s.session_type.value, s.target_duration_minutes, s.target_load, s.key_session)
                             for s in baseline.sessions if s.discipline != "competition")
            captured = Counter((s.date, s.sport, s.role, s.target_duration_minutes, s.allocated_load, s.key_session)
                               for s in comparison.actual_placement)
            if comparison.week_start != week_start or actual != captured or comparison.actual_sessions != sum(actual.values()):
                raise ValueError("STALE_INTENT_COMPARISON")
        ref("intent_shadow", intent_shadow, f"weeks[{week_start}]")
    if intent is not None:
        if (intent.athlete_id, intent.context_fingerprint, intent.week_start, intent.week_end) != (
                artifact.athlete_id, artifact.context_fingerprint, week.week_start, week.week_end):
            raise ValueError("INTENT_SCOPE_MISMATCH")
        ids = [s.intent_id for s in intent.session_intents]
        if len(set(ids)) != len(ids):
            raise ValueError("DUPLICATE_SESSION_INTENT")
        intent_ref = ref("weekly_intent", intent)
    else:
        ids = []
        intent_ref = None

    identity = EvaluationIdentity(athlete_id=artifact.athlete_id, context_fingerprint=artifact.context_fingerprint,
        week_start=week.week_start, week_end=week.week_end, route=route, calendar=calendar,
        artifact_fingerprint=artifact.fingerprint, artifact_snapshot=artifact_ref.snapshot,
        result_snapshot=week_ref.snapshot, intent_snapshot=intent_ref.snapshot if intent_ref else None)
    inventory = {}
    if built is not None:
        if intent is None or (built.athlete_id, built.context_fingerprint, built.week_start, built.intent_snapshot) != (
                artifact.athlete_id, artifact.context_fingerprint, week_start, context_fingerprint(intent)):
            raise ValueError("BUILD_SNAPSHOT_SCOPE_MISMATCH")
        for record in built.records:
            if record.intent_id in inventory or record.intent_id not in ids:
                raise ValueError("DUPLICATE_OR_FOREIGN_BUILD_INTENT")
            desired = next(s for s in intent.session_intents if s.intent_id == record.intent_id)
            if (record.workout.context_fingerprint != artifact.context_fingerprint or record.workout.session_type.value != desired.role
                    or (record.workout.buildable and record.workout.sport != desired.sport)):
                raise ValueError("BUILD_WORKOUT_BINDING_MISMATCH")
            inventory[record.intent_id] = record.workout
        ref("intent_build_snapshot", built)

    offset = sum(len(w.sessions) for w in artifact.session_plan.weeks[:artifact.session_plan.weeks.index(baseline)])
    final = () if experimental else artifact.sessions[offset:offset+len(week.sessions)]
    if not experimental and tuple(p.prescription for p in final) != week.sessions:
        raise ValueError("ARTIFACT_RESULT_BINDING_MISMATCH")
    for pair in final:
        workout = pair.workout
        if (workout.context_fingerprint != artifact.context_fingerprint or workout.session_type != pair.prescription.session_type
                or (workout.buildable and (workout.definition is None or workout.sport != pair.prescription.discipline))):
            raise ValueError("FINAL_WORKOUT_SCOPE_MISMATCH")
    assigned = {}
    ambiguous = False
    observed = {}
    if comparison is not None:
        for observation in comparison.actual_placement:
            if observation.intent_id is not None:
                if observation.intent_id in observed or observation.intent_id not in ids:
                    raise ValueError("DUPLICATE_OR_FOREIGN_COMPARISON_INTENT")
                observed[observation.intent_id] = observation
    for desired in intent.session_intents if intent else ():
        observation = observed.get(desired.intent_id)
        matches = [i for i, s in enumerate(week.sessions) if _prescription_key(s) == _intent_key(desired)
                   and (observation is None or s.date == observation.date)]
        competing = sum(_intent_key(s) == _intent_key(desired) and
            (observation is None or s.intent_id not in observed or observed[s.intent_id].date == observation.date)
            for s in intent.session_intents)
        if len(matches) == competing == 1:
            assigned[desired.intent_id] = matches[0]
        elif matches:
            ambiguous = True
    if ambiguous:
        limitations.append("AMBIGUOUS_ROLE_MATCH_NO_PERSISTENT_INTENT_ID_ON_WORKOUT")
    unplaced = {s.session.intent_id: s.reason for s in structural.unplaced} if structural and not experimental else {}
    if structural is not None and not experimental:
        placed_ids = structural.placed_intent_ids
        if (len(set(placed_ids)) != len(placed_ids) or len(unplaced) != len(structural.unplaced)
                or set(placed_ids) & set(unplaced) or set(placed_ids) | set(unplaced) != set(ids)
                or structural.placed != len(placed_ids)
                or structural.placed != sum(s.discipline != "competition" for s in baseline.sessions)):
            raise ValueError("STRUCTURAL_SESSION_PARTITION_MISMATCH")
        if any(key in unplaced for key in assigned):
            raise ValueError("CONTRADICTORY_PLACEMENT_EVIDENCE")
    rows = []
    used = set()
    for ordinal, desired in enumerate(intent.session_intents if intent else ()):
        index = assigned.get(desired.intent_id)
        workout = inventory.get(desired.intent_id)
        wr = ref("intent_build_snapshot", built, f"records[{desired.intent_id}].workout") if workout else None
        construction = "BUILT" if workout and workout.buildable else "NOT_BUILT" if workout or (built and built.complete) else "UNKNOWN"
        if index is not None:
            used.add(index)
            if final:
                actual = final[index].workout
                if actual.context_fingerprint != artifact.context_fingerprint or actual.session_type != week.sessions[index].session_type:
                    raise ValueError("FINAL_WORKOUT_SCOPE_MISMATCH")
                if workout and (workout.buildable != actual.buildable or _content(workout) != _content(actual)):
                    raise ValueError("BUILD_FINAL_CONTENT_MISMATCH")
                if built and built.complete and workout is None and actual.buildable:
                    raise ValueError("COMPLETE_BUILD_INVENTORY_OMITS_ASSIGNED_WORKOUT")
                construction = "BUILT" if actual.buildable else "NOT_BUILT"
                wr = ref("artifact", artifact, f"sessions[{offset+index}].workout")
            placement = "ASSIGNED"
        else:
            placement = "UNASSIGNED" if desired.intent_id in unplaced else "UNKNOWN"
        rows.append(EvaluatedSession(reference=context_fingerprint((identity, desired.intent_id)), intent_id=desired.intent_id,
            result_index=index, construction=construction, placement=placement, workout=wr,
            provenance=("EXISTING_COMPARISON_ATTRIBUTE_MATCH" if comparison else "UNIQUE_PRESCRIPTION_ATTRIBUTES") if index is not None else
                "STRUCTURAL_UNPLACED" if placement == "UNASSIGNED" else "INTENT_ONLY",
            reason=unplaced.get(desired.intent_id)))
    for index, prescription in enumerate(week.sessions):
        if index in used:
            continue
        competition = prescription.discipline == "competition"
        actual = final[index].workout if final else None
        rows.append(EvaluatedSession(reference=context_fingerprint((identity, "result", index)), intent_id=None, result_index=index,
            construction="NOT_APPLICABLE" if competition else "BUILT" if actual and actual.buildable else "NOT_BUILT" if actual else "UNKNOWN",
            placement="ASSIGNED", workout=ref("artifact", artifact, f"sessions[{offset+index}].workout") if actual else None,
            provenance="COMPETITION_NOT_TRAINING_INTENT" if competition else "RESULT_WITHOUT_UNAMBIGUOUS_INTENT_LINK"))

    quantities = []
    def datum(name, semantic, unit, value, source, *, coverage=None, reason="SOURCE_UNAVAILABLE", na=False):
        quantities.append(EvaluationDatum(name=name, semantic=semantic, unit=unit, value=value,
            state="NOT_APPLICABLE" if na else "KNOWN" if value is not None else "UNKNOWN", source=source,
            coverage=coverage, reason=reason if value is None else None))

    datum("requested_frequency", "TARGET", "sessions", intent.requested_sessions if intent else None, intent_ref)
    datum("intended_frequency", "TARGET", "sessions", intent.resolved_sessions if intent else None, intent_ref)
    training = [s for s in week.sessions if s.discipline != "competition"]
    datum("assigned_frequency", "PLANNING_RESULT", "sessions", len(training), week_ref)
    unresolved = any(r.placement == "UNKNOWN" for r in rows)
    datum("unassigned_frequency", "PLANNING_RESULT", "sessions", len(unplaced) if structural and not experimental else None,
          ref("structural_week", structural) if structural and not experimental else None)
    # Ambiguous matching must not double count separate intent and result rows.
    built_count = sum(r.construction == "BUILT" for r in rows if r.construction != "NOT_APPLICABLE")
    construction_known = bool(intent is not None) and not ambiguous and not unresolved and all(r.construction != "UNKNOWN" for r in rows)
    datum("built_frequency", "DERIVED", "sessions", built_count if construction_known else None, week_ref,
          reason="NO_COMPLETE_SESSION_LEVEL_BUILD_INVENTORY_OR_AMBIGUOUS_LINK")
    datum("weekly_duration_target", "TARGET", "minutes", intent.weekly_minutes_target if intent else None, intent_ref)
    minutes = sum(s.target_duration_minutes for s in training) if all(s.target_duration_minutes is not None for s in training) else None
    datum("assigned_duration", "PRESCRIPTION", "minutes", minutes, week_ref, reason="UNKNOWN_PRESCRIPTION_DURATION")
    datum("competition_duration", "PRESCRIPTION", "minutes", None, week_ref, na=True,
          reason="COMPETITION_DURATION_NOT_ESTIMATED_IN_CURRENT_DOMAIN")
    datum("weekly_load_target", "TARGET", "load_units", week.budget_target_load, week_ref)
    datum("assigned_load", "PRESCRIPTION", "load_units", week.planned_load, week_ref)
    datum("observed_load", "OBSERVED", "load_units", None, None, reason="NO_OBSERVED_ACTIVITY_INPUT")

    evaluations = []
    def existing(name, obj=None, *, source=None, state=None, reason="SOURCE_UNAVAILABLE"):
        status = state or ("REFERENCED" if obj is not None else "NOT_EVALUABLE")
        evaluations.append(ExistingEvaluation(name=name, state=status,
            sources=(ref(source or name, obj),) if obj is not None else (), reason=None if status == "REFERENCED" else reason))
    existing("intent_vs_final", comparison)
    existing("target_vs_assigned_load", week, state="REFERENCED" if week.load_delta is not None else "NOT_EVALUABLE",
             reason="EXISTING_WEEK_LOAD_DELTA_UNAVAILABLE")
    reconciliation = None
    if artifact.load_reconciliation is not None and not experimental:
        reconciliation = _one(artifact.load_reconciliation.weeks, lambda w: w.week_start == week_start, "LOAD_WEEK_SCOPE")
        expected = tuple((s.date, s.discipline, s.session_type.value, s.target_load) for s in training)
        recorded = tuple((s.date, s.sport, s.session_type, s.allocated_load) for s in reconciliation.sessions)
        if expected != recorded or reconciliation.weekly_load_budget != week.budget_target_load:
            raise ValueError("STALE_LOAD_RECONCILIATION")
    existing("estimated_load_vs_budget", reconciliation,
             state="REFERENCED" if reconciliation and reconciliation.within_tolerance is not None else "NOT_EVALUABLE",
             reason="EXISTING_ESTIMATE_VS_BUDGET_UNAVAILABLE")
    existing("assigned_vs_estimated_load", state="DEFERRED", reason="NO_EXISTING_DIRECT_COMPARISON_NO_NEW_FORMULA_7_1")
    lr = ref("load_reconciliation", reconciliation) if reconciliation else None
    datum("workout_estimated_load", "ESTIMATE", "load_units",
          reconciliation.prescribed_estimated_total if reconciliation and reconciliation.coverage == "COMPLETE" else None,
          lr, coverage=reconciliation.coverage if reconciliation else None, reason="NO_COMPLETE_WORKOUT_LOAD_ESTIMATE")
    datum("estimated_load_known_subtotal", "ESTIMATE", "load_units", reconciliation.known_subtotal if reconciliation else None,
          lr, coverage=reconciliation.coverage if reconciliation else None)
    datum("unassigned_estimated_load", "ESTIMATE", "load_units", None, None,
          na=bool(structural and not experimental and not unplaced),
          reason="NO_UNASSIGNED_TRAINING_SESSIONS" if structural and not experimental and not unplaced else "NO_BOUND_UNASSIGNED_LOAD_ESTIMATES")
    volume_week = None
    if volume is not None:
        if volume.context_fingerprint != artifact.context_fingerprint:
            raise ValueError("VOLUME_CONTEXT_MISMATCH")
        vw = _one(volume.weeks, lambda w: w.intent.week_start == week_start, "VOLUME_WEEK_SCOPE")
        vi = vw.intent.planning_intent
        if intent is None or (vi.athlete_id, vi.context_fingerprint, vi.week_start, vi.week_end, vi.session_intents) != (
                intent.athlete_id, intent.context_fingerprint, intent.week_start, intent.week_end, intent.session_intents):
            raise ValueError("VOLUME_INTENT_MISMATCH")
        if volume_result_snapshot != context_fingerprint(baseline):
            raise ValueError("VOLUME_REQUIRES_EXPLICIT_RESULT_SNAPSHOT")
        if not experimental:
            volume_week = vw
    existing("volume", volume_week)
    datum("prescribed_volume_minutes", "PRESCRIPTION", "minutes", volume_week.actual_minutes if volume_week else None,
          ref("volume", volume_week) if volume_week else None)
    if search is not None:
        if (search.athlete_id, search.context_fingerprint, search.plan_fingerprint) != (
                artifact.athlete_id, artifact.context_fingerprint, artifact.session_plan.fingerprint):
            raise ValueError("SEARCH_REPORT_SCOPE_MISMATCH")
        if not experimental:
            ref("search_report", search, f"attempts[week_start={week_start}]")
    existing("calendar_candidate", calendar_validation)
    existing("public_warnings", week, source="result_week")
    if strength_timing is not None:
        if strength_timing.artifact_fingerprint != artifact.fingerprint:
            raise ValueError("STRENGTH_ARTIFACT_MISMATCH")
        if not experimental:
            strengths = [p for p in final if p.prescription.discipline == "strength"]
            for p in strengths:
                row = _one(strength_timing.evaluations, lambda e: e.estimate.workout_fingerprint == p.workout.fingerprint,
                           "STRENGTH_WORKOUT_BINDING")
                if row.estimate.athlete_id != artifact.athlete_id or row.scheduled_date != p.prescription.date:
                    raise ValueError("STRENGTH_ATHLETE_OR_DATE_MISMATCH")
            ref("strength_timing_shadow", strength_timing, f"evaluations[week_start={week_start}]")
    limitations += ["BUILD_ATTEMPT_COUNTS_ARE_NOT_SESSION_WORKOUT_BINDINGS", "STRENGTH_EFFECTIVE_DURATION_REMAINS_LEGACY",
                    "EXISTING_LOAD_INTERVAL_AND_QUALITY_ARE_NOT_CALIBRATED_STATISTICAL_CONFIDENCE"]
    if experimental:
        limitations.append("CANDIDATE_WORKOUTS_LOAD_VOLUME_SEARCH_AND_UNPLACED_NOT_SUPPLIED_FOR_THIS_RESULT")
    missing = tuple(q.name for q in quantities if q.state == "UNKNOWN") + tuple(e.name for e in evaluations if e.state == "NOT_EVALUABLE")
    payload = dict(identity=identity, sources=tuple(references), quantities=tuple(quantities), sessions=tuple(rows),
                   evaluations=tuple(evaluations), missing=missing, limitations=tuple(limitations))
    return UnifiedWeekEvaluation(**payload, fingerprint=context_fingerprint(dict(version=VERSION, **payload)))
