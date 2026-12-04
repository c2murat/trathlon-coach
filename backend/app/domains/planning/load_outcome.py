"""Pure load adapter for the existing unified shadow evaluation.

No estimator is invoked here. Common-scale arithmetic follows prescribed_load's
existing aggregation contract; it is not physiological calibration or causality.
"""
from decimal import Decimal
from typing import Literal

from pydantic import model_validator

from app.domains.planning.contracts import FrozenModel, context_fingerprint
from app.domains.planning.unified_evaluation import (
    VERSION as ASSEMBLY_VERSION, EvaluationIdentity, IntentBuildSnapshot, SourceReference, UnifiedWeekEvaluation,
)
from app.domains.planning.intent_outcome import (
    VERSION as OUTCOME_VERSION, Coverage, FactualComparison, IntentOutcomeReconciliation, compare_values,
)
from app.domains.planning.prescribed_load import VERSION as ESTIMATE_VERSION, PrescribedLoadEstimate, rounded
from app.domains.planning.preview import TrainingPlanPreviewArtifact
from app.domains.planning.session_planning import WeeklySessionPlan
from app.domains.planning.weekly_intent import SPORTS, WeeklyPlanningIntent

VERSION = "0.8G.2E.1-load-outcome-shadow-7.3"
SCALE = "existing_reconcile_plan_load_points"
METHODS = frozenset({"cycling_power", "running_pace", "swimming_css", "duration_only", "strength_rpe", "strength_duration"})


class LoadMeasure(FrozenModel):
    subject: str
    name: str
    semantic: Literal["BUDGET", "SESSION_TARGET", "ASSIGNED", "ESTIMATE", "OBSERVED"]
    value: Decimal | None
    known_subtotal: Decimal | None = None
    minimum: Decimal | None = None
    maximum: Decimal | None = None
    unit: str = "load_units"
    method_family: str = SCALE
    methods: tuple[str, ...] = ()
    coverage: Coverage
    quality: str | None = None
    sources: tuple[SourceReference, ...]
    reason: str | None = None
    limitations: tuple[str, ...] = ()
    aggregation_role: Literal["TOTAL", "DISJOINT_COMPONENT", "OVERLAPPING_VIEW"] = "TOTAL"

    @model_validator(mode="after")
    def totals_and_intervals(self):
        if (self.coverage == "COMPLETE") != (self.value is not None):
            raise ValueError("LOAD_TOTAL_COVERAGE")
        for value in (self.value,self.known_subtotal,self.minimum,self.maximum):
            if value is not None and (not value.is_finite() or value < 0):
                raise ValueError("INVALID_LOAD_QUANTITY")
        if (self.minimum is None) != (self.maximum is None):
            raise ValueError("LOAD_INTERVAL_PAIR")
        if self.minimum is not None and (self.coverage != "COMPLETE" or not self.minimum <= self.value <= self.maximum):
            raise ValueError("LOAD_INTERVAL_SCOPE")
        return self


class LoadComparison(FrozenModel):
    fact: FactualComparison
    absolute_difference: Decimal | None
    relative_difference_percent: Decimal | None
    relative_reason: str | None


class ArithmeticRelation(FrozenModel):
    subject: str
    name: str
    left: Decimal | None
    parts: tuple[Decimal, ...] | None
    residual: Decimal | None
    sources: tuple[SourceReference, ...]
    reason: str | None = None
    causal_claimed: Literal[False] = False

    @model_validator(mode="after")
    def exact_identity(self):
        if self.residual is not None and (self.left is None or self.parts is None or self.left-sum(self.parts,Decimal(0)) != self.residual):
            raise ValueError("INVALID_ARITHMETIC_RESIDUAL")
        return self


class SuppliedWorkoutLoad(FrozenModel):
    intent_id: str
    workout_fingerprint: str
    workout_snapshot: str
    estimate: PrescribedLoadEstimate


class UnassignedLoadEvidence(FrozenModel):
    identity: EvaluationIdentity
    evaluation_fingerprint: str
    outcome_fingerprint: str
    build_snapshot: str
    records: tuple[SuppliedWorkoutLoad, ...]


class SessionLoadOutcome(FrozenModel):
    intent_id: str | None
    result_index: int | None
    discipline: str | None
    construction: str
    placement: str
    target: LoadMeasure
    assigned: LoadMeasure
    estimate: LoadMeasure


class UnifiedLoadReconciliation(FrozenModel):
    version: str = VERSION
    mode: Literal["SHADOW_NO_DECISION_EFFECT"] = "SHADOW_NO_DECISION_EFFECT"
    identity: EvaluationIdentity
    evaluation_fingerprint: str
    outcome_fingerprint: str
    measures: tuple[LoadMeasure, ...]
    comparisons: tuple[LoadComparison, ...]
    relations: tuple[ArithmeticRelation, ...]
    sessions: tuple[SessionLoadOutcome, ...]
    duration_comparisons: tuple[FactualComparison, ...]
    limitations: tuple[str, ...]
    activation_authorized: Literal[False] = False
    fingerprint: str


def unknown(subject,name,semantic,sources=(),reason="SOURCE_UNAVAILABLE",coverage="UNAVAILABLE"):
    return LoadMeasure(subject=subject,name=name,semantic=semantic,value=None,coverage=coverage,sources=tuple(sources),reason=reason)


def declared(subject,name,semantic,value,sources):
    return LoadMeasure(subject=subject,name=name,semantic=semantic,value=value,known_subtotal=value,
        coverage="COMPLETE" if value is not None else "UNAVAILABLE",sources=tuple(sources),
        reason=None if value is not None else "UNKNOWN_DECLARED_LOAD")


def estimate_measure(subject,estimate,sources):
    if estimate is None:
        return unknown(subject,"workout_estimate","ESTIMATE",sources)
    if (estimate.algorithm_version != ESTIMATE_VERSION or estimate.method != "EXISTING_METHODS_LOAD_INTERVAL_MIDPOINT"
            or not set(estimate.methods) <= METHODS or (estimate.coverage != "UNAVAILABLE" and not estimate.methods)):
        return unknown(subject,"workout_estimate","ESTIMATE",sources,"UNSUPPORTED_ESTIMATE_VERSION_OR_METHOD")
    coverage = estimate.coverage if estimate.quality != "UNAVAILABLE" else "UNAVAILABLE"
    complete = coverage == "COMPLETE" and estimate.value is not None
    subtotal = estimate.known_subtotal if estimate.known_duration_seconds > 0 else None
    return LoadMeasure(subject=subject,name="workout_estimate",semantic="ESTIMATE",value=estimate.value if complete else None,
        known_subtotal=subtotal,minimum=estimate.minimum if complete else None,maximum=estimate.maximum if complete else None,
        methods=estimate.methods,coverage="COMPLETE" if complete else "PARTIAL" if subtotal is not None else "UNAVAILABLE",
        quality=estimate.quality,sources=tuple(sources),reason=None if complete else "PARTIAL_OR_UNAVAILABLE_ESTIMATE_NOT_TOTAL",
        limitations=estimate.warnings)


def aggregate(subject,name,semantic,parts,sources,*,scope_complete=True,role="TOTAL"):
    parts=tuple(parts);refs=tuple(dict.fromkeys((*sources,*(r for p in parts for r in p.sources))))
    if len({p.subject for p in parts}) != len(parts):
        raise ValueError("DUPLICATE_LOAD_COMPONENT")
    if any(p.unit != "load_units" or p.method_family != SCALE for p in parts):
        return unknown(subject,name,semantic,refs,"INCOMPATIBLE_METHODS_OR_UNITS")
    complete=scope_complete and all(p.coverage == "COMPLETE" for p in parts)
    known=[p.known_subtotal for p in parts if p.known_subtotal is not None]
    subtotal=sum(known,Decimal(0)) if known else Decimal(0) if not parts and scope_complete else None
    value=sum((p.value for p in parts),Decimal(0)) if complete else None
    interval=complete and bool(parts) and all(p.minimum is not None for p in parts)
    return LoadMeasure(subject=subject,name=name,semantic=semantic,value=value,known_subtotal=subtotal,
        minimum=sum((p.minimum for p in parts),Decimal(0)) if interval else None,
        maximum=sum((p.maximum for p in parts),Decimal(0)) if interval else None,
        methods=tuple(sorted({m for p in parts for m in p.methods})),coverage="COMPLETE" if complete else "PARTIAL" if subtotal is not None else "UNAVAILABLE",
        quality="UNAVAILABLE" if parts and all(p.quality == "UNAVAILABLE" for p in parts) else "LOW" if any(p.quality == "LOW" for p in parts) else "MEDIUM" if parts and all(p.quality == "MEDIUM" for p in parts) else None,
        sources=refs,reason=None if complete else "INCOMPLETE_COMPONENT_OR_LINEAGE_COVERAGE",aggregation_role=role,
        limitations=tuple(sorted({s for p in parts for s in p.limitations})))


def compare_load(left: LoadMeasure,right: LoadMeasure,*,name):
    refs=tuple(dict.fromkeys(left.sources+right.sources));reason=None
    if left.unit != right.unit:reason="INCOMPATIBLE_UNITS"
    elif left.method_family != right.method_family or left.method_family != SCALE:reason="INCOMPATIBLE_METHOD_FAMILIES"
    elif "OBSERVED" in (left.semantic,right.semantic):reason="NO_BOUND_OBSERVED_LOAD_ADAPTER"
    elif not left.sources or not right.sources:reason="INSUFFICIENT_PROVENANCE"
    elif left.subject != right.subject:reason="INCOMPATIBLE_COMPARISON_SCOPE"
    elif not ({(r.source,r.snapshot) for r in left.sources} & {(r.source,r.snapshot) for r in right.sources}):reason="NO_COMMON_SOURCE_BINDING"
    coverage="UNAVAILABLE" if reason else "NOT_APPLICABLE" if "NOT_APPLICABLE" in (left.coverage,right.coverage) else (
        "COMPLETE" if left.coverage == right.coverage == "COMPLETE" else "PARTIAL" if "PARTIAL" in (left.coverage,right.coverage) else "UNAVAILABLE")
    fact=compare_values(left.subject,name,left.unit,left.value,right.value,refs,coverage=coverage,
        reason=reason or "INCOMPLETE_LOAD_COVERAGE",requirement="FACTUAL_EXISTING_PLANNING_SCALE_NOT_PHYSIOLOGICAL_EQUIVALENCE")
    delta=fact.difference
    percent=rounded(delta/left.value*100) if delta is not None and left.value is not None and left.value > 0 else None
    return LoadComparison(fact=fact,absolute_difference=abs(delta) if delta is not None else None,
        relative_difference_percent=percent,relative_reason=None if percent is not None else "ZERO_OR_UNKNOWN_DENOMINATOR_OR_INVALID_COMPARISON")


def _seal(model,version,fields):
    if model.version != version or model.activation_authorized is not False or context_fingerprint(dict(version=version,**model.model_dump(mode="python",include=set(fields)))) != model.fingerprint:
        raise ValueError("UNSEALED_OR_UNSUPPORTED_SHADOW_SOURCE")


def reconcile_load(evaluation: UnifiedWeekEvaluation,outcome: IntentOutcomeReconciliation,*,
    artifact: TrainingPlanPreviewArtifact | None=None,intent: WeeklyPlanningIntent | None=None,
    week: WeeklySessionPlan | None=None,built: IntentBuildSnapshot | None=None,unassigned_estimates: UnassignedLoadEvidence | None=None):
    _seal(evaluation,ASSEMBLY_VERSION,("identity","sources","quantities","sessions","evaluations","missing","limitations"))
    _seal(outcome,OUTCOME_VERSION,("identity","evaluation_fingerprint","comparisons","sessions","unassigned","existing_load_evaluations","context_evidence","limitations"))
    if outcome.identity != evaluation.identity or outcome.evaluation_fingerprint != evaluation.fingerprint:
        raise ValueError("LOAD_OUTCOME_SCOPE_MISMATCH")
    identity=evaluation.identity;candidate=identity.calendar == "EXPERIMENTAL_CANDIDATE"
    er=SourceReference(source="unified_evaluation",snapshot=evaluation.fingerprint,path="$")
    rr=SourceReference(source="intent_outcome",snapshot=outcome.fingerprint,path="$")
    limits=["EXISTING_COMBINED_PLANNING_POINTS_NOT_CALIBRATED_PHYSIOLOGICAL_EQUIVALENCE",
        "EXISTING_ESTIMATE_VALUES_INTERVALS_QUALITY_NOT_OBSERVED_OR_STATISTICAL_CONFIDENCE",
        "ARITHMETIC_IDENTITIES_ARE_NOT_CAUSAL_EXPLANATIONS","STRENGTH_DURATION_LEGACY_UNCHANGED"]
    def bound(name,obj):
        digest=context_fingerprint(obj) if obj is not None else None
        return next((r for r in evaluation.sources if r.source == name and r.snapshot == digest),None)
    ar=bound("artifact",artifact)
    if artifact is not None and (ar is None or (artifact.athlete_id,artifact.context_fingerprint,artifact.fingerprint) != (identity.athlete_id,identity.context_fingerprint,identity.artifact_fingerprint)):
        artifact=None;ar=None;limits.append("ARTIFACT_NOT_BOUND")
    ir=bound("weekly_intent",intent)
    if intent is not None and (ir is None or (intent.athlete_id,intent.context_fingerprint,intent.week_start,intent.week_end) !=
            (identity.athlete_id,identity.context_fingerprint,identity.week_start,identity.week_end)):
        intent=None;ir=None;limits.append("INTENT_NOT_BOUND")
    if week is None and artifact is not None and not candidate:
        week=next((w for w in artifact.session_plan.weeks if w.week_start == identity.week_start),None)
    wr=bound("result_week",week)
    if week is not None and (wr is None or (week.week_start,week.week_end) != (identity.week_start,identity.week_end)):
        week=None;wr=None;limits.append("RESULT_NOT_BOUND")
    desired={s.intent_id:s for s in intent.session_intents} if intent else {}
    if intent and len(desired) != len(intent.session_intents):raise ValueError("DUPLICATE_LOAD_INTENT")
    ids=[s.intent_id for s in outcome.sessions if s.intent_id is not None];indices=[s.result_index for s in outcome.sessions if s.result_index is not None]
    if len(set(ids)) != len(ids) or len(set(indices)) != len(indices):raise ValueError("DUPLICATE_LOAD_LINEAGE")
    # Existing reconciliation belongs to the artifact's effective placed list only.
    estimates={};reconciliation=None
    if artifact is not None and week is not None and not candidate and artifact.load_reconciliation is not None:
        matches=[w for w in artifact.load_reconciliation.weeks if w.week_start == identity.week_start]
        if len(matches) != 1:raise ValueError("LOAD_RECONCILIATION_WEEK_SCOPE")
        reconciliation=matches[0];training=[(j,s) for j,s in enumerate(week.sessions) if s.discipline != "competition"]
        if (tuple((s.date,s.discipline,s.session_type.value,s.target_load) for _,s in training) !=
                tuple((s.date,s.sport,s.session_type,s.allocated_load) for s in reconciliation.sessions)):
            raise ValueError("LOAD_RECONCILIATION_SESSION_BINDING")
        estimates={j:(r.prescribed_load_estimate,SourceReference(source="artifact",snapshot=ar.snapshot,path=f"load_reconciliation.weeks[{identity.week_start}].sessions[{n}]"))
                   for n,((j,s),r) in enumerate(zip(training,reconciliation.sessions,strict=True))}
    supplements={}
    if unassigned_estimates is not None:
        b_ref=bound("intent_build_snapshot",built)
        valid=(not candidate and built is not None and b_ref is not None and intent is not None and
            built.athlete_id == identity.athlete_id and built.context_fingerprint == identity.context_fingerprint and
            built.week_start == identity.week_start and built.intent_snapshot == identity.intent_snapshot and
            unassigned_estimates.identity == identity and unassigned_estimates.evaluation_fingerprint == evaluation.fingerprint and
            unassigned_estimates.outcome_fingerprint == outcome.fingerprint and unassigned_estimates.build_snapshot == b_ref.snapshot)
        if not valid:limits.append("UNASSIGNED_ESTIMATES_NOT_BOUND")
        else:
            drafts={r.intent_id:r.workout for r in built.records};unplaced={s.intent_id for s in outcome.sessions if s.placement == "UNASSIGNED" and s.construction == "BUILT"}
            if len(drafts) != len(built.records):raise ValueError("DUPLICATE_LOAD_BUILD_RECORD")
            for record in unassigned_estimates.records:
                if record.intent_id in supplements:raise ValueError("DUPLICATE_UNASSIGNED_ESTIMATE")
                draft=drafts.get(record.intent_id)
                if (record.intent_id not in unplaced or draft is None or not draft.buildable or draft.fingerprint != record.workout_fingerprint
                        or context_fingerprint(draft) != record.workout_snapshot or draft.context_fingerprint != identity.context_fingerprint):
                    raise ValueError("UNASSIGNED_WORKOUT_ESTIMATE_BINDING")
                supplements[record.intent_id]=(record.estimate,SourceReference(source="unassigned_estimates",snapshot=context_fingerprint(unassigned_estimates),path=f"records[{record.intent_id}]"))
    rows=[]
    for row in outcome.sessions:
        desired_session=desired.get(row.intent_id)
        actual=None
        if week is not None and row.result_index is not None:
            if row.result_index >= len(week.sessions):raise ValueError("LOAD_INDEX_OUTSIDE_WEEK")
            actual=week.sessions[row.result_index]
            if actual.discipline == "competition":continue
        subject=row.intent_id or f"result:{row.result_index}"
        target=declared(subject,"session_target","SESSION_TARGET",desired_session.allocated_load if desired_session else None,tuple(r for r in (er,ir) if r))
        assigned=declared(subject,"assigned","ASSIGNED",actual.target_load if actual else None,tuple(r for r in (er,wr) if r))
        data=estimates.get(row.result_index) if row.result_index is not None else supplements.get(row.intent_id)
        estimate=estimate_measure(subject,data[0] if data else None,(data[1],) if data else (er,))
        if row.construction == "NOT_BUILT":
            estimate=unknown(subject,"workout_estimate","ESTIMATE",(er,),"NO_BUILT_WORKOUT_TO_ESTIMATE",coverage="NOT_APPLICABLE")
        rows.append(SessionLoadOutcome(intent_id=row.intent_id,result_index=row.result_index,
            discipline=actual.discipline if actual else desired_session.sport if desired_session else None,
            construction=row.construction,placement=row.placement,target=target,assigned=assigned,estimate=estimate))
    measures=[];comparisons=[];relations=[]
    budget=next((b for b in artifact.weekly_budget_plan.budgets if b.week_start == identity.week_start),None) if artifact else None
    for sport in ("week",*SPORTS):
        selected=[r for r in rows if sport == "week" or r.discipline == sport]
        refs=tuple(r for r in (er,rr,ir,wr) if r)
        intended=[r for r in selected if r.intent_id is not None]
        result=[r for r in selected if r.result_index is not None]
        unplaced=[r for r in intended if r.placement == "UNASSIGNED"]
        unresolved=any(r.placement == "UNKNOWN" for r in intended)
        raw_budget=week.budget_target_load if week is not None and sport == "week" else next((d.target_load for d in budget.disciplines if d.discipline == sport),None) if budget and sport != "week" else None
        b=declared(sport,"budget","BUDGET",raw_budget,tuple(r for r in (wr,ar) if r))
        t=aggregate(sport,"intended_target","SESSION_TARGET",[r.target for r in intended],refs,scope_complete=intent is not None)
        a=aggregate(sport,"assigned","ASSIGNED",[r.assigned for r in result],refs,scope_complete=week is not None)
        e=aggregate(sport,"estimated_assigned","ESTIMATE",[r.estimate for r in result],refs,scope_complete=week is not None)
        known_built=[r for r in selected if r.construction == "BUILT"]
        c=aggregate(sport,"constructed_target","SESSION_TARGET",[r.target for r in known_built],refs,
            scope_complete=intent is not None and not any(r.construction == "UNKNOWN" for r in intended))
        ce=aggregate(sport,"estimated_constructed","ESTIMATE",[r.estimate for r in known_built],refs,
            scope_complete=intent is not None and not any(r.construction == "UNKNOWN" for r in intended))
        u=aggregate(sport,"unassigned_target","SESSION_TARGET",[r.target for r in unplaced],refs,scope_complete=intent is not None and not unresolved)
        ue=aggregate(sport,"estimated_built_unassigned","ESTIMATE",[r.estimate for r in unplaced if r.construction != "NOT_BUILT"],refs,
            scope_complete=intent is not None and not unresolved and all(r.construction != "UNKNOWN" for r in unplaced))
        nb=aggregate(sport,"not_built_target","SESSION_TARGET",[r.target for r in intended if r.construction == "NOT_BUILT"],refs,
            scope_complete=intent is not None and not any(r.construction == "UNKNOWN" for r in intended),role="OVERLAPPING_VIEW")
        groups=[aggregate(sport,"unassigned_"+state.lower()+"_target","SESSION_TARGET",[r.target for r in unplaced if r.construction == state],refs,
            scope_complete=intent is not None and not unresolved,role="DISJOINT_COMPONENT") for state in ("BUILT","NOT_BUILT","UNKNOWN")]
        measures.extend((b,t,a,e,c,ce,u,ue,nb,*groups))
        pairs=((b,a,"budget_vs_assigned"),(a,e,"assigned_vs_estimated"),(b,e,"budget_vs_estimated"),
               (c,a,"constructed_target_vs_assigned"),(ce,e,"constructed_estimate_vs_assigned"),(b,t,"budget_vs_intended_target"))
        current=[compare_load(left,right,name=name) for left,right,name in pairs];comparisons.extend(current)
        def relation(name,left,parts,reason=None):
            valid=left is not None and all(p is not None for p in parts)
            relations.append(ArithmeticRelation(subject=sport,name=name,left=left if valid else None,parts=tuple(parts) if valid else None,
                residual=left-sum(parts,Decimal(0)) if valid else None,sources=refs,reason=None if valid else reason or "INCOMPLETE_OR_INCOMPATIBLE_COMPONENTS"))
        relation("estimated_minus_budget_identity",current[2].fact.difference,(current[0].fact.difference,current[1].fact.difference))
        relation("target_gap_after_identified_unassigned",t.value-a.value if t.value is not None and a.value is not None else None,(u.known_subtotal,))
        relation("assigned_minus_budget_target_partition",current[0].fact.difference,
                 (current[5].fact.difference,-u.known_subtotal if u.known_subtotal is not None else None))
        relation("constructed_estimate_partition",ce.value,(e.value,ue.value))
        relation("intended_target_construction_partition",t.value,(c.value,nb.value))
    measures.append(unknown("week","observed_load","OBSERVED",(er,),"NO_BOUND_OBSERVED_ACTIVITY_SOURCE"))
    if candidate:limits.append("CANDIDATE_ESTIMATES_CONSTRUCTION_NOT_INHERITED_FROM_EFFECTIVE")
    # Keep 7.2 intact; its deferral marker is historical, not a 7.3 limitation.
    limits.extend(s for s in outcome.limitations if s != "LOAD_UNCERTAINTY_RECONCILIATION_DEFERRED")
    data=dict(identity=identity,evaluation_fingerprint=evaluation.fingerprint,outcome_fingerprint=outcome.fingerprint,
        measures=tuple(measures),comparisons=tuple(comparisons),relations=tuple(relations),sessions=tuple(rows),
        duration_comparisons=tuple(f for f in outcome.comparisons if f.name in {"nominal_duration","workout_volume_minutes"}),limitations=tuple(dict.fromkeys(limits)))
    return UnifiedLoadReconciliation(**data,fingerprint=context_fingerprint(dict(version=VERSION,**data)))
