"""Factual adapter over the 7.1 shadow contract, never a planner or load policy.

No new matching: consume existing unique lineage or explicit producer evidence.
Equality/differences describe planning fields, not observed completion or sports
regression. Snapshot provenance does not authenticate external producer claims.
"""
from collections import Counter
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from app.domains.planning.contracts import FrozenModel, context_fingerprint
from app.domains.planning.unified_evaluation import (
    VERSION as ASSEMBLY_VERSION, EvaluationDatum, EvaluationIdentity, ExistingEvaluation,
    SourceReference, UnifiedWeekEvaluation,
)
from app.domains.planning.weekly_intent import WeeklyPlanningIntent, SPORTS
from app.domains.planning.session_planning import WeeklySessionPlan, SessionPurpose
from app.domains.planning.preview import TrainingPlanPreviewArtifact
from app.domains.planning.calendar_search_diagnostics import CalendarSearchReport
from app.domains.planning.calendar_candidate_validation import CalendarCandidateValidation
from app.domains.planning.weekly_distribution import LONG_TYPES

VERSION = "0.8G.2E.1-intent-outcome-shadow-7.2"
Scalar = Decimal | int | str | bool | tuple[str, ...] | None
Coverage = Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "NOT_APPLICABLE"]


class FactualComparison(FrozenModel):
    subject: str
    name: str
    unit: str
    target: Scalar
    result: Scalar
    known_result_subtotal: Decimal | int | None = None
    difference: Decimal | None = None
    coverage: Coverage
    finding: Literal["MATCH", "DIFFERENT", "UNKNOWN", "NOT_APPLICABLE"]
    sources: tuple[SourceReference, ...]
    requirement: str = "DESCRIPTIVE_NOT_NEW_HARD_RULE"
    reason: str | None = None

    @model_validator(mode="after")
    def valid_difference(self):
        if self.coverage != "COMPLETE" and (self.difference is not None or self.finding not in {"UNKNOWN", "NOT_APPLICABLE"}):
            raise ValueError("INCOMPLETE_COMPARISON_CANNOT_CLAIM_TOTAL_DIFFERENCE")
        if self.difference is not None and (isinstance(self.target, bool) or isinstance(self.result, bool)
                or not isinstance(self.target, (int, Decimal)) or not isinstance(self.result, (int, Decimal))
                or self.difference != Decimal(self.result)-Decimal(self.target)):
            raise ValueError("INVALID_FACTUAL_DIFFERENCE")
        return self


class IntentResultLink(FrozenModel):
    intent_id: str
    result_index: int = Field(ge=0)


class ProducerSessionLinks(FrozenModel):
    evaluation_fingerprint: str
    identity: EvaluationIdentity
    producer: str = Field(min_length=1)
    links: tuple[IntentResultLink, ...]


class SessionOutcome(FrozenModel):
    intent_id: str | None
    result_index: int | None
    construction: str
    placement: str
    satisfaction: Literal["SATISFIED", "PARTIALLY_SATISFIED", "NOT_SATISFIED", "NOT_EVALUABLE", "AMBIGUOUS"]
    comparisons: tuple[FactualComparison, ...]
    reason: str | None = None


class UnassignedOutcome(FrozenModel):
    intent_id: str
    discipline: str | None
    role: str | None
    priority: str | None
    duration_minutes: int | None
    allocated_load: Decimal | None
    raw_reason: str | None
    reason_kind: Literal["HARD_CAP_PROVEN", "LOCAL_DISCARD", "SEARCH_LIMIT", "INSUFFICIENT_CONTEXT", "UNKNOWN"]
    evidence_scope: str
    sources: tuple[SourceReference, ...]
    global_infeasibility_claimed: Literal[False] = False


class IntentOutcomeReconciliation(FrozenModel):
    version: str = VERSION
    mode: Literal["SHADOW_NO_DECISION_EFFECT"] = "SHADOW_NO_DECISION_EFFECT"
    identity: EvaluationIdentity
    evaluation_fingerprint: str
    comparisons: tuple[FactualComparison, ...]
    sessions: tuple[SessionOutcome, ...]
    unassigned: tuple[UnassignedOutcome, ...]
    existing_load_evaluations: tuple[ExistingEvaluation, ...]
    context_evidence: tuple[SourceReference, ...]
    limitations: tuple[str, ...]
    activation_authorized: Literal[False] = False
    fingerprint: str


def compare_values(subject, name, unit, target, result, sources=(), *, coverage=None,
                   known_result=None, reason=None, requirement="DESCRIPTIVE_NOT_NEW_HARD_RULE"):
    scope = coverage or ("COMPLETE" if target is not None and result is not None else "UNAVAILABLE")
    finding = "NOT_APPLICABLE" if scope == "NOT_APPLICABLE" else "UNKNOWN"
    difference = None
    if scope == "COMPLETE":
        if target is None or result is None:
            raise ValueError("COMPLETE_COMPARISON_REQUIRES_BOTH_VALUES")
        finding = "MATCH" if target == result else "DIFFERENT"
        if not isinstance(target, bool) and not isinstance(result, bool) and isinstance(target, (Decimal, int)) and isinstance(result, (Decimal, int)):
            difference = Decimal(result)-Decimal(target)
    return FactualComparison(subject=subject, name=name, unit=unit, target=target, result=result,
        known_result_subtotal=known_result, difference=difference, coverage=scope, finding=finding,
        sources=tuple(sources), requirement=requirement, reason=reason if scope != "COMPLETE" else None)


def compare_datums(subject, name, target: EvaluationDatum, result: EvaluationDatum):
    refs = tuple(r for r in (target.source, result.source) if r is not None)
    if target.unit != result.unit:
        return compare_values(subject,name,f"{target.unit} != {result.unit}",target.value,result.value,refs,
                              coverage="UNAVAILABLE",reason="INCOMPATIBLE_UNITS_NO_CONVERSION")
    if "NOT_APPLICABLE" in (target.state, result.state):
        return compare_values(subject,name,target.unit,target.value,result.value,refs,coverage="NOT_APPLICABLE",reason="SOURCE_NOT_APPLICABLE")
    partial = target.coverage == "PARTIAL" or result.coverage == "PARTIAL"
    return compare_values(subject,name,target.unit,target.value,result.value,refs,
        coverage="PARTIAL" if partial else None, reason="PARTIAL_OR_UNKNOWN_SOURCE" if partial else "UNKNOWN_TARGET_OR_RESULT")


def reconcile_intent_outcome(
    evaluation: UnifiedWeekEvaluation, *, intent: WeeklyPlanningIntent | None = None,
    week: WeeklySessionPlan | None = None, artifact: TrainingPlanPreviewArtifact | None = None,
    search: CalendarSearchReport | None = None, calendar_validation: CalendarCandidateValidation | None = None,
    links: ProducerSessionLinks | None = None,
) -> IntentOutcomeReconciliation:
    """Consume already assembled evidence. Missing/mismatched sources stay unknown.

    Explicit producer links can explain differing fields; the adapter never
    derives substitutions or links by sport/date/duration proximity.
    """
    payload = evaluation.model_dump(mode="python",include={"identity","sources","quantities","sessions","evaluations","missing","limitations"})
    if context_fingerprint(dict(version=ASSEMBLY_VERSION,**payload)) != evaluation.fingerprint:
        raise ValueError("UNSEALED_UNIFIED_EVALUATION")
    identity = evaluation.identity
    er = SourceReference(source="unified_evaluation",snapshot=evaluation.fingerprint,path="$")
    limitations = ["FACTUAL_PLANNING_COMPARISONS_NOT_OBSERVED_COMPLETION", "NO_GLOBAL_COMPLIANCE_SCORE_OR_HORIZON_CERTIFICATE",
                   "LOAD_UNCERTAINTY_RECONCILIATION_DEFERRED", "NO_JUSTIFIED_EXCLUSION_STATE_IN_CURRENT_CONTRACTS"]
    def bound(name, value):
        if value is None:
            return None
        digest = context_fingerprint(value)
        return next((r for r in evaluation.sources if r.source == name and r.snapshot == digest),None)
    ir = bound("weekly_intent",intent)
    if intent is not None and (ir is None or (intent.athlete_id,intent.context_fingerprint,intent.week_start,intent.week_end) !=
            (identity.athlete_id,identity.context_fingerprint,identity.week_start,identity.week_end)):
        limitations.append("INTENT_SOURCE_NOT_BOUND")
        intent = None; ir = None
    if artifact is not None:
        if (context_fingerprint(artifact),artifact.fingerprint,artifact.athlete_id,artifact.context_fingerprint) != (
                identity.artifact_snapshot,identity.artifact_fingerprint,identity.athlete_id,identity.context_fingerprint):
            limitations.append("ARTIFACT_SOURCE_NOT_BOUND");artifact = None
        elif week is None and identity.calendar != "EXPERIMENTAL_CANDIDATE":
            week = next((w for w in artifact.session_plan.weeks if w.week_start == identity.week_start),None)
    wr = bound("result_week",week)
    if week is not None and (wr is None or context_fingerprint(week) != identity.result_snapshot or
            (week.week_start,week.week_end) != (identity.week_start,identity.week_end)):
        limitations.append("RESULT_SOURCE_NOT_BOUND");week = None; wr = None
    sr = bound("search_report",search)
    if search is not None and (sr is None or identity.calendar == "EXPERIMENTAL_CANDIDATE" or
            (search.athlete_id,search.context_fingerprint) != (identity.athlete_id,identity.context_fingerprint)):
        limitations.append("SEARCH_SOURCE_NOT_BOUND");search = None;sr = None
    cr = bound("calendar_candidate",calendar_validation)
    if calendar_validation is not None and (cr is None or identity.calendar == "EFFECTIVE" or
            (calendar_validation.athlete_id,calendar_validation.context_fingerprint,calendar_validation.week_start) !=
            (identity.athlete_id,identity.context_fingerprint,identity.week_start)):
        limitations.append("CALENDAR_SOURCE_NOT_BOUND");calendar_validation = None; cr = None
    quantities = {q.name:q for q in evaluation.quantities}
    comparisons = []
    for name,left,right in (("resolved_vs_assigned_frequency","intended_frequency","assigned_frequency"),
            ("requested_vs_assigned_frequency","requested_frequency","assigned_frequency"),
            ("intended_vs_built_frequency","intended_frequency","built_frequency"),
            ("nominal_duration","weekly_duration_target","assigned_duration"),
            ("workout_volume_minutes","weekly_duration_target","prescribed_volume_minutes")):
        comparison = compare_datums("week",name,quantities[left],quantities[right])
        if "frequency" in name:
            requirement = "EXPLICIT_REQUEST_SUBJECT_TO_EXISTING_ADJUSTMENTS" if name.startswith("requested") else (
                "RESOLVED_EXPLICIT_INTENT" if intent and intent.frequency_source == "explicit" else
                "OBSERVATIONAL_LEGACY" if intent else "AUTHORITY_UNKNOWN")
            comparison = comparison.model_copy(update={"requirement":requirement})
        comparisons.append(comparison)
    targets = {s.intent_id:s for s in intent.session_intents} if intent else {}
    if intent and len(targets) != len(intent.session_intents):
        raise ValueError("DUPLICATE_INTENT_ID")
    row_by_id = {r.intent_id:r for r in evaluation.sessions if r.intent_id is not None}
    if len(row_by_id) != sum(r.intent_id is not None for r in evaluation.sessions):
        raise ValueError("DUPLICATE_LINEAGE_INTENT")
    result_rows = {r.result_index:r for r in evaluation.sessions if r.result_index is not None}
    if len(result_rows) != sum(r.result_index is not None for r in evaluation.sessions):
        raise ValueError("DUPLICATE_LINEAGE_RESULT")
    mapping = {key:r.result_index for key,r in row_by_id.items() if r.result_index is not None}
    link_ref = None
    if links is not None:
        if links.identity != identity or links.evaluation_fingerprint != evaluation.fingerprint:
            limitations.append("PRODUCER_LINKS_NOT_BOUND")
        elif intent is None or week is None:
            limitations.append("PRODUCER_LINKS_REQUIRE_BOUND_INTENT_AND_RESULT")
        else:
            ids = [r.intent_id for r in links.links];indices = [r.result_index for r in links.links]
            if len(set(ids)) != len(ids) or len(set(indices)) != len(indices):
                raise ValueError("DUPLICATE_PRODUCER_LINK")
            for link in links.links:
                if link.intent_id not in targets or link.result_index >= len(week.sessions) or week.sessions[link.result_index].discipline == "competition":
                    raise ValueError("FOREIGN_PRODUCER_LINK")
                if (link.intent_id in mapping and mapping[link.intent_id] != link.result_index) or any(
                        key != link.intent_id and index == link.result_index for key,index in mapping.items()):
                    raise ValueError("CONTRADICTORY_PRODUCER_LINK")
                mapping[link.intent_id] = link.result_index
            link_ref = SourceReference(source="producer_session_links",snapshot=context_fingerprint(links),path="links")
    if week is None:
        mapping = {}
    # Counts of result rows use result indices once; unknown lineage is not an extra session.
    assigned_counts = Counter(s.discipline for s in week.sessions if s.discipline != "competition") if week else None
    build_counts = Counter()
    if week:
        for index,row in result_rows.items():
            if index >= len(week.sessions):
                raise ValueError("LINEAGE_INDEX_OUTSIDE_RESULT")
            if row.construction == "BUILT" and week.sessions[index].discipline != "competition":
                build_counts[week.sessions[index].discipline] += 1
    for key,row in row_by_id.items():
        if key in targets and row.placement == "UNASSIGNED" and row.construction == "BUILT":
            build_counts[targets[key].sport] += 1
    requirement = "RESOLVED_EXPLICIT_INTENT" if intent and intent.frequency_source == "explicit" else "OBSERVATIONAL_LEGACY" if intent else "AUTHORITY_UNKNOWN"
    sessions = []; unassigned = []
    ambiguous_flag = any("AMBIGUOUS_ROLE_MATCH" in s for s in evaluation.limitations)
    used = set()
    for key,row in row_by_id.items():
        desired = targets.get(key)
        index = mapping.get(key)
        actual = week.sessions[index] if week is not None and index is not None else None
        if index is not None:used.add(index)
        construction = row.construction
        if actual is not None and index in result_rows:
            construction = result_rows[index].construction
        placement = "ASSIGNED" if actual else row.placement
        facts = []
        if desired:
            expected = {"discipline":desired.sport,"role":desired.role,"purpose":desired.purpose,"priority":desired.importance,
                "key_session":desired.key_session,"long_session":desired.role in LONG_TYPES,
                "recovery":None if desired.purpose is None else desired.purpose == SessionPurpose.RECOVERY.value,
                "intensity":desired.intensity,"goals":tuple(sorted(map(str,desired.related_goal_ids))),"nominal_duration":desired.target_duration_minutes}
            observed = {"discipline":actual.discipline,"role":actual.session_type.value,"purpose":actual.purpose.value,"priority":actual.priority.value,
                "key_session":actual.key_session,"long_session":actual.session_type.value in LONG_TYPES,
                "recovery":actual.purpose == SessionPurpose.RECOVERY,"intensity":actual.intensity.value,
                "goals":tuple(sorted(map(str,actual.related_goal_ids))),"nominal_duration":actual.target_duration_minutes} if actual else {}
            refs = tuple(r for r in (er,ir,wr,link_ref) if r is not None)
            for name,value in expected.items():
                facts.append(compare_values(key,name,"minutes" if name == "nominal_duration" else "classification",
                    value,observed.get(name),refs,reason="NO_VERIFIED_RESULT_LINK_OR_UNKNOWN_FIELD"))
        if placement == "UNASSIGNED":
            kind = "UNKNOWN"; scope = "DECLARED_REASON_ONLY_NO_GLOBAL_PROOF"
            evidence = [er] + ([ir] if ir else [])
            if desired and week and row.reason in {"MAX_WEEKLY_SESSIONS","WEEKLY_LIMIT_INCLUDING_COMPETITION"} and len(week.sessions) >= intent.max_weekly_sessions:
                kind = "HARD_CAP_PROVEN";scope = "CURRENT_WEEK_CAPACITY_NO_ADD_WITHOUT_REPLACEMENT";evidence.append(wr)
            elif search and any(a.week_start == identity.week_start and a.limit_cutoffs for a in search.attempts):
                kind = "SEARCH_LIMIT";scope = "WEEK_ATTEMPT_CUTOFF_NOT_INDIVIDUAL_CAUSAL_PROOF";evidence.append(sr)
            elif search and any(a.week_start == identity.week_start and a.input_quality == "INSUFFICIENT" for a in search.attempts):
                kind = "INSUFFICIENT_CONTEXT";evidence.append(sr)
            elif row.reason == "NO_FEASIBLE_DAY_FOR_DURATION_COMPATIBILITY_AND_AVAILABILITY":
                kind = "LOCAL_DISCARD"
            unassigned.append(UnassignedOutcome(intent_id=key,discipline=desired.sport if desired else None,role=desired.role if desired else None,
                priority=desired.importance if desired else None,duration_minutes=desired.target_duration_minutes if desired else None,
                allocated_load=desired.allocated_load if desired else None,raw_reason=row.reason,reason_kind=kind,evidence_scope=scope,sources=tuple(evidence)))
        if desired is None:
            satisfaction = "NOT_EVALUABLE"
            outcome_reason = "INTENT_SOURCE_UNAVAILABLE"
        elif construction == "NOT_BUILT":
            satisfaction = "NOT_SATISFIED"
            outcome_reason = "EXPLICIT_BUILD_EVIDENCE_NOT_BUILT"
        elif construction == "BUILT" and placement == "UNASSIGNED":
            satisfaction = "PARTIALLY_SATISFIED"
            outcome_reason = "BUILT_BUT_NOT_ASSIGNED_NO_GLOBAL_INFEASIBILITY_CLAIM"
        elif actual is None and row.placement == "UNKNOWN" and ambiguous_flag:
            satisfaction = "AMBIGUOUS"
            outcome_reason = "AMBIGUOUS_EXISTING_LINEAGE_NOT_REMATCHED"
        elif actual and construction == "BUILT" and facts and all(f.coverage == "COMPLETE" for f in facts):
            satisfaction = "PARTIALLY_SATISFIED" if any(f.finding == "DIFFERENT" for f in facts) else "SATISFIED"
            outcome_reason = "VERIFIED_FIELD_DIFFERENCES_NO_SPORTS_REGRESSION_CLAIM" if satisfaction == "PARTIALLY_SATISFIED" else "MATCH_IN_PLANNING_SCOPE_NOT_OBSERVED_COMPLETION"
        else:
            satisfaction = "NOT_EVALUABLE"
            outcome_reason = "INCOMPLETE_FIELDS_CONSTRUCTION_OR_VERIFIED_RESULT_LINK"
        sessions.append(SessionOutcome(intent_id=key,result_index=index,construction=construction,placement=placement,
            satisfaction=satisfaction,comparisons=tuple(facts),reason=outcome_reason))
    if week:
        for index,row in result_rows.items():
            if index not in used and week.sessions[index].discipline != "competition":
                sessions.append(SessionOutcome(intent_id=None,result_index=index,construction=row.construction,placement="ASSIGNED",
                    satisfaction="NOT_EVALUABLE",comparisons=(),reason="UNLINKED_RESULT_NOT_AUTOMATICALLY_ADDITIONAL"))
    if intent:
        expected_counts = Counter(s.sport for s in intent.session_intents)
        complete_build = quantities["built_frequency"].state == "KNOWN"
        for sport in SPORTS:
            refs = tuple(r for r in (er,ir,wr) if r is not None)
            comparisons.append(compare_values(sport,"assigned_frequency","sessions",expected_counts[sport],
                assigned_counts[sport] if assigned_counts is not None else None,refs,reason="RESULT_SOURCE_UNAVAILABLE",requirement=requirement))
            comparisons.append(compare_values(sport,"built_frequency","sessions",expected_counts[sport],build_counts[sport] if complete_build and week else None,
                refs,coverage=None if complete_build and week else "PARTIAL" if build_counts[sport] else "UNAVAILABLE",
                known_result=build_counts[sport] if week else None,reason="CONSTRUCTION_OR_LINEAGE_COVERAGE_INCOMPLETE",requirement=requirement))
            target_minutes = next((c.volume_minutes_target for c in intent.desired_composition if c.sport == sport),None)
            ss = [s for s in week.sessions if s.discipline == sport] if week else None
            minutes = sum(s.target_duration_minutes for s in ss) if ss is not None and all(s.target_duration_minutes is not None for s in ss) else None
            comparisons.append(compare_values(sport,"nominal_duration","minutes",target_minutes,minutes,refs,reason="NO_EQUIVALENT_DURATION_TARGET_OR_RESULT"))
    else:
        for sport in SPORTS:
            comparisons.append(compare_values(sport,"assigned_frequency","sessions",None,
                assigned_counts[sport] if assigned_counts is not None else None,(er,),reason="INTENT_NOT_BOUND",requirement=requirement))
    comparisons.append(compare_values("week","additional_assigned_sessions","sessions",0,
        max(0,int(quantities["assigned_frequency"].value)-int(quantities["intended_frequency"].value))
            if all(quantities[n].state == "KNOWN" for n in ("assigned_frequency","intended_frequency")) else None,
        (er,),reason="UNKNOWN_FREQUENCY",requirement="NET_COUNT_ONLY_NOT_SESSION_IDENTITY"))
    comparisons.append(compare_values("week","missing_assigned_sessions","sessions",0,
        max(0,int(quantities["intended_frequency"].value)-int(quantities["assigned_frequency"].value))
            if all(quantities[n].state == "KNOWN" for n in ("assigned_frequency","intended_frequency")) else None,
        (er,),reason="UNKNOWN_FREQUENCY",requirement="NET_COUNT_ONLY_NOT_SESSION_IDENTITY"))
    existing_load = tuple(e for e in evaluation.evaluations if "load" in e.name)
    context_refs = tuple(r for r in (sr,cr) if r is not None)
    if cr is None:limitations.append("CONTEXT_AND_FALLBACK_NOT_EXPANDED_WITHOUT_BOUND_SOURCE")
    else:
        limitations.extend(calendar_validation.not_evaluable)
        limitations.append("CALENDAR_COMPARISON_SCOPE_"+calendar_validation.comparison_scope)
        if calendar_validation.fallback_required:limitations.append("EXISTING_CALENDAR_FALLBACK_REQUIRED")
    if sr is not None:limitations.append("SEARCH_ATTEMPT_SCOPE_NOT_FINAL_RESULT_CERTIFICATE")
    if intent is None:limitations.append("INTENT_BODY_UNAVAILABLE_COUNTS_ONLY")
    if identity.calendar == "EXPERIMENTAL_CANDIDATE":limitations.append("CANDIDATE_CONSTRUCTION_AND_LOAD_NOT_INHERITED_FROM_EFFECTIVE")
    data = dict(identity=identity,evaluation_fingerprint=evaluation.fingerprint,comparisons=tuple(comparisons),sessions=tuple(sessions),
                unassigned=tuple(unassigned),existing_load_evaluations=existing_load,context_evidence=context_refs,limitations=tuple(limitations))
    return IntentOutcomeReconciliation(**data,fingerprint=context_fingerprint(dict(version=VERSION,**data)))
