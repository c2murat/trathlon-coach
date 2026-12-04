"""Pure, internal notices from sealed evaluations; no evaluation or decision IO.

Fact identity is semantic, never message-text similarity. Existing severity is
source metadata only. Public warnings and acceptance are outside this module.
"""
from collections import Counter, defaultdict
import json
from typing import Literal

from pydantic import model_validator

from app.domains.planning.contracts import FrozenModel, canonical_json, context_fingerprint
from app.domains.planning.unified_evaluation import VERSION as E_VERSION, EvaluationIdentity, SourceReference, UnifiedWeekEvaluation
from app.domains.planning.intent_outcome import VERSION as O_VERSION, Coverage, IntentOutcomeReconciliation
from app.domains.planning.load_outcome import VERSION as L_VERSION, UnifiedLoadReconciliation
from app.domains.planning.preview import TrainingPlanPreviewArtifact
from app.domains.planning.weekly_intent import PlanningIntentShadowReport
from app.domains.planning.session_planning import WeeklySessionPlan
from app.domains.planning.calendar_search_diagnostics import CalendarSearchReport
from app.domains.planning.calendar_candidate_validation import CalendarCandidateValidation
from app.domains.planning.strength_timing_policy import StrengthTemporalPolicyReport

VERSION="0.8G.2E.1-unified-diagnostics-shadow-7.4"
Category=Literal["HARD_CONSTRAINT","FACTUAL_DIFFERENCE","SOFT_PREFERENCE","SEARCH_LIMITATION",
    "INFORMATION_INSUFFICIENT","NOT_EVALUABLE","ESTIMATION_UNCERTAINTY","TECHNICAL","INFORMATIONAL"]


class OriginalDiagnostic(FrozenModel):
    code: str
    source: SourceReference
    scope: Literal["HORIZON","WEEK","SESSION","SEARCH_ATTEMPT"]
    subject: str
    context: str
    severity: str | None = None
    blocking: bool | None = None


class UnifiedNotice(FrozenModel):
    identity: EvaluationIdentity
    code: str
    category: Category
    scope: Literal["WEEK","SESSION","SEARCH_ATTEMPT"]
    subject: str
    fact: str
    coverage: Coverage
    evidence: tuple[SourceReference, ...]
    policy_origins: tuple[OriginalDiagnostic, ...] = ()
    severity: str | None = None
    existing_blocking: bool | None = None
    factual_reason: str
    audience: Literal["AUDIT_ONLY","REVIEW_CANDIDATE"] = "AUDIT_ONLY"
    limitations: tuple[str, ...] = ()
    identifier: str

    @model_validator(mode="after")
    def no_invented_severity(self):
        if self.severity is not None and not any((o.severity,o.blocking)==(self.severity,self.existing_blocking) for o in self.policy_origins):
            raise ValueError("NOTICE_SEVERITY_REQUIRES_EXISTING_POLICY_SOURCE")
        return self


class DiagnosticConflict(FrozenModel):
    identity: EvaluationIdentity
    kind: Literal["SOURCE_CONFLICT","APPARENT_DIMENSIONS"]
    subject: str
    dimension: str
    values: tuple[str, ...]
    evidence: tuple[SourceReference, ...]
    reason: str


class UnifiedDiagnostics(FrozenModel):
    version: str = VERSION
    mode: Literal["SHADOW_NO_PUBLIC_WARNING_OR_DECISION_EFFECT"] = "SHADOW_NO_PUBLIC_WARNING_OR_DECISION_EFFECT"
    identity: EvaluationIdentity
    evaluation_fingerprint: str
    outcome_fingerprint: str
    load_fingerprint: str
    original_diagnostics: tuple[OriginalDiagnostic, ...]
    notices: tuple[UnifiedNotice, ...]
    conflicts: tuple[DiagnosticConflict, ...]
    suppressed: tuple[tuple[str,int], ...]
    duplicate_evidence_merged: int
    limitations: tuple[str, ...]
    acceptance_effect: Literal[False] = False
    activation_authorized: Literal[False] = False
    fingerprint: str


def _ordered(values):
    return tuple(sorted(set(values),key=canonical_json))


def make_notice(identity,code,category,subject,fact,evidence,*,scope="WEEK",coverage="COMPLETE",
                origins=(),reason=None,audience="AUDIT_ONLY",limitations=()):
    text=canonical_json(fact)
    key=dict(identity=identity,code=code,category=category,scope=scope,subject=subject,fact=text,coverage=coverage)
    levels={(o.severity,o.blocking) for o in origins if o.severity is not None}
    severity,blocking=next(iter(levels)) if len(levels)==1 else (None,None)
    return UnifiedNotice(**key,evidence=_ordered(evidence),policy_origins=_ordered(origins),severity=severity,
        existing_blocking=blocking,factual_reason=reason or code,audience=audience,limitations=tuple(sorted(set(limitations))),identifier=context_fingerprint(dict(version=VERSION,**key)))


def merge_notices(notices):
    grouped=defaultdict(list)
    for n in notices:
        key=(n.identity,n.code,n.category,n.scope,n.subject,n.fact,n.coverage)
        grouped[key].append(n)
    merged=[];conflicts=[]
    for rows in grouped.values():
        n=rows[0];origins=_ordered(o for row in rows for o in row.policy_origins)
        evidence=_ordered(r for row in rows for r in row.evidence)
        levels={(o.severity,o.blocking) for o in origins if o.severity is not None}
        if len(levels)>1:
            conflicts.append(DiagnosticConflict(identity=n.identity,kind="SOURCE_CONFLICT",subject=n.subject,
                dimension="EXISTING_POLICY_SEVERITY",values=tuple(sorted(canonical_json(x) for x in levels)),evidence=evidence,
                reason="CONFLICTING_EXISTING_SEVERITIES_NO_PRECEDENCE_CHOSEN"))
        merged.append(make_notice(n.identity,n.code,n.category,n.subject,json.loads(n.fact),evidence,
            scope=n.scope,coverage=n.coverage,origins=origins,reason=n.code,
            audience="AUDIT_ONLY" if any(r.audience=="AUDIT_ONLY" for r in rows) else "REVIEW_CANDIDATE",
            limitations=tuple(s for r in rows for s in r.limitations)))
    return tuple(sorted(merged,key=lambda n:n.identifier)),len(notices)-len(merged),tuple(conflicts)


def _verify(model,version,fields):
    if model.version != version or model.activation_authorized is not False or context_fingerprint(dict(version=version,**model.model_dump(mode="python",include=set(fields)))) != model.fingerprint:
        raise ValueError("UNSEALED_DIAGNOSTIC_SOURCE")


def generate_unified_diagnostics(evaluation: UnifiedWeekEvaluation,outcome: IntentOutcomeReconciliation,load: UnifiedLoadReconciliation,*,
    artifact: TrainingPlanPreviewArtifact | None=None,week: WeeklySessionPlan | None=None,
    intent_shadow: PlanningIntentShadowReport | None=None,search: CalendarSearchReport | None=None,
    calendar_validation: CalendarCandidateValidation | None=None,strength_timing: StrengthTemporalPolicyReport | None=None):
    _verify(evaluation,E_VERSION,("identity","sources","quantities","sessions","evaluations","missing","limitations"))
    _verify(outcome,O_VERSION,("identity","evaluation_fingerprint","comparisons","sessions","unassigned","existing_load_evaluations","context_evidence","limitations"))
    _verify(load,L_VERSION,("identity","evaluation_fingerprint","outcome_fingerprint","measures","comparisons","relations","sessions","duration_comparisons","limitations"))
    if not (evaluation.identity==outcome.identity==load.identity and outcome.evaluation_fingerprint==load.evaluation_fingerprint==evaluation.fingerprint and load.outcome_fingerprint==outcome.fingerprint):
        raise ValueError("DIAGNOSTIC_EVALUATION_SCOPE_MISMATCH")
    identity=evaluation.identity;candidate=identity.calendar=="EXPERIMENTAL_CANDIDATE"
    er=SourceReference(source="unified_evaluation",snapshot=evaluation.fingerprint,path="$")
    ore=SourceReference(source="intent_outcome",snapshot=outcome.fingerprint,path="$")
    lr=SourceReference(source="load_outcome",snapshot=load.fingerprint,path="$")
    raw=[];original=[];suppressed=Counter();claims=defaultdict(list);conflicts=[]
    limits=["SHADOW_NOT_PUBLIC_COPY_OR_ACCEPTANCE_GATE","ABSENCE_OF_NOTICES_IS_NOT_VALIDITY_OR_GLOBAL_FEASIBILITY",
            "FACTUAL_LOAD_DIFFERENCE_IS_NOT_PHYSIOLOGICAL_OVERLOAD","POLICY_METADATA_DOES_NOT_CHANGE_ACCEPTANCE"]
    def bound(name,obj):
        digest=context_fingerprint(obj) if obj is not None else None
        return next((r for r in evaluation.sources if r.source==name and r.snapshot==digest),None)
    def emit(code,category,subject,fact,refs,**kwargs):
        raw.append(make_notice(identity,code,category,subject,fact,refs,**kwargs))
    def claim(dimension,subject,value,refs):
        if value not in {"UNKNOWN","NOT_APPLICABLE"}:claims[(dimension,subject)].append((canonical_json(value),tuple(refs)))
    def apparent(subject,dimension,reason,refs):
        conflicts.append(DiagnosticConflict(identity=identity,kind="APPARENT_DIMENSIONS",subject=subject,dimension=dimension,
            values=(),evidence=_ordered(refs),reason=reason))
    def comparison(f,ref,family):
        refs=tuple(f.sources)+(ref,)
        if f.coverage=="NOT_APPLICABLE":suppressed["NOT_APPLICABLE_NO_INCIDENCE"]+=1;return
        if f.finding=="MATCH":suppressed["MATCH_NO_INCIDENCE"]+=1;return
        if f.coverage!="COMPLETE":
            emit("COMPARISON_NOT_EVALUABLE","ESTIMATION_UNCERTAINTY" if f.coverage=="PARTIAL" else "NOT_EVALUABLE",f.subject,
                f.model_dump(mode="json",exclude={"sources"}),refs,coverage=f.coverage,reason=f.reason or "COMPARISON_SOURCE_INCOMPLETE",
                scope="SESSION" if family=="session" else "WEEK")
            return
        code="LOAD_PLANNING_DIFFERENCE" if family=="load" else "FREQUENCY_DIFFERENCE" if "frequency" in f.name or f.name in {"additional_assigned_sessions","missing_assigned_sessions"} else "VOLUME_DURATION_DIFFERENCE" if f.name in {"nominal_duration","workout_volume_minutes"} else "PLANNING_FIELD_DIFFERENCE"
        emit(code,"FACTUAL_DIFFERENCE",f.subject,f.model_dump(mode="json",exclude={"sources"}),refs,
            scope="SESSION" if family=="session" else "WEEK",audience="REVIEW_CANDIDATE" if code=="FREQUENCY_DIFFERENCE" else "AUDIT_ONLY",
            limitations=("NOT_A_SPORTS_REGRESSION_OR_COMPENSATION_RECOMMENDATION",))
    unplaced={u.intent_id:u for u in outcome.unassigned}
    for source,rows,ref in (("7.1",evaluation.sessions,er),("7.2",outcome.sessions,ore),("7.3",load.sessions,lr)):
        for i,row in enumerate(rows):
            subject=row.intent_id or f"result:{row.result_index}"
            r=ref.model_copy(update={"path":f"sessions[{i}]"})
            claim("construction",subject,row.construction,(r,));claim("placement",subject,row.placement,(r,))
            if row.intent_id is None and row.construction=="NOT_APPLICABLE":continue
            if row.placement=="UNASSIGNED":
                u=unplaced.get(row.intent_id)
                refs=(r,ore)+tuple(u.sources if u else ())
                if source=="7.3":refs+=row.estimate.sources
                emit("SESSION_UNASSIGNED","FACTUAL_DIFFERENCE",subject,{"placement":"UNASSIGNED",
                    "priority":u.priority if u else None,"reason_kind":u.reason_kind if u else "UNKNOWN","raw_reason":u.raw_reason if u else None},
                    refs,scope="SESSION",audience="REVIEW_CANDIDATE",limitations=("NO_GLOBAL_INFEASIBILITY_OR_CAUSAL_LOAD_ATTRIBUTION",))
            if row.construction=="NOT_BUILT":
                emit("SESSION_NOT_BUILT","FACTUAL_DIFFERENCE",subject,{"construction":"NOT_BUILT"},(r,),scope="SESSION",audience="REVIEW_CANDIDATE")
    for i,row in enumerate(outcome.sessions):
        r=ore.model_copy(update={"path":f"sessions[{i}]"})
        if row.satisfaction=="AMBIGUOUS":
            emit("SESSION_LINEAGE_AMBIGUOUS","INFORMATION_INSUFFICIENT",row.intent_id or f"result:{row.result_index}",
                {"satisfaction":"AMBIGUOUS"},(r,),scope="SESSION",coverage="UNAVAILABLE")
        if row.construction=="BUILT" and row.placement=="UNASSIGNED":
            apparent(row.intent_id,"CONSTRUCTION_VS_PLACEMENT","CONSTRUCTION_DOES_NOT_IMPLY_ASSIGNMENT",(er,r,lr))
        for j,f in enumerate(row.comparisons):comparison(f,r.model_copy(update={"path":f"sessions[{i}].comparisons[{j}]"}),"session")
    for i,f in enumerate(outcome.comparisons):comparison(f,ore.model_copy(update={"path":f"comparisons[{i}]"}),"intent")
    for i,c in enumerate(load.comparisons):comparison(c.fact,lr.model_copy(update={"path":f"comparisons[{i}]"}),"load")
    for i,f in enumerate(load.duration_comparisons):comparison(f,lr.model_copy(update={"path":f"duration_comparisons[{i}]"}),"intent")
    for i,m in enumerate(load.measures):
        if m.subject!="week":continue
        if m.semantic=="OBSERVED":suppressed["OBSERVED_ACTIVITY_NOT_IN_SCOPE"]+=1;continue
        if m.name in {"estimated_assigned","estimated_constructed"} and m.coverage!="COMPLETE":
            emit("LOAD_ESTIMATE_INCOMPLETE","ESTIMATION_UNCERTAINTY","week",{"measure":m.name,"coverage":m.coverage},
                (lr.model_copy(update={"path":f"measures[{i}]"}),)+m.sources,coverage=m.coverage)
        if m.name=="estimated_assigned" and m.quality in {"LOW","UNAVAILABLE"}:
            emit("LOAD_ESTIMATE_QUALITY","ESTIMATION_UNCERTAINTY","week",{"quality":m.quality,"coverage":m.coverage,"methods":m.methods},
                (lr.model_copy(update={"path":f"measures[{i}]"}),)+m.sources,coverage=m.coverage,
                limitations=("QUALITY_IS_NOT_CALIBRATED_STATISTICAL_CONFIDENCE",))
    unknown_construction=tuple(sorted(r.intent_id or f"result:{r.result_index}" for r in outcome.sessions if r.construction=="UNKNOWN"))
    if unknown_construction:
        emit("CONSTRUCTION_INFORMATION_MISSING","INFORMATION_INSUFFICIENT","week",{"lineages":unknown_construction},(er,ore,lr),coverage="UNAVAILABLE")
    for i,r in enumerate(load.relations):
        if r.residual is None:suppressed["ARITHMETIC_RELATION_UNAVAILABLE"]+=1
        elif r.residual==0:suppressed["ARITHMETIC_IDENTITY_NO_INCIDENCE"]+=1
        else:emit("UNATTRIBUTED_ARITHMETIC_RESIDUE","TECHNICAL",r.subject,{"relation":r.name,"residual":str(r.residual)},
            (lr.model_copy(update={"path":f"relations[{i}]"}),)+r.sources,limitations=("ARITHMETIC_NOT_CAUSAL",))
    global_match=any(f.name=="resolved_vs_assigned_frequency" and f.finding=="MATCH" for f in outcome.comparisons)
    if global_match and any(f.name=="assigned_frequency" and f.subject!="week" and f.finding=="DIFFERENT" for f in outcome.comparisons):
        apparent("week","GLOBAL_VS_DISCIPLINE_FREQUENCY","DIFFERENT_SCOPES_NOT_A_SOURCE_CONFLICT",(ore,))
    assigned_match=any(c.fact.name=="budget_vs_assigned" and c.fact.subject=="week" and c.fact.finding=="MATCH" for c in load.comparisons)
    if assigned_match and any(m.name=="estimated_assigned" and m.subject=="week" and m.coverage!="COMPLETE" for m in load.measures):
        apparent("week","ASSIGNED_VS_ESTIMATED_LOAD","ASSIGNMENT_MATCH_DOES_NOT_COMPLETE_ESTIMATION",(lr,))

    ar=bound("artifact",artifact)
    if artifact is not None and ar is None:suppressed["ARTIFACT_NOT_BOUND"]+=1;artifact=None
    if week is None and artifact is not None and not candidate:
        week=next((w for w in artifact.session_plan.weeks if w.week_start==identity.week_start),None)
    wr=bound("result_week",week)
    if week is not None and wr is None:suppressed["RESULT_WEEK_NOT_BOUND"]+=1;week=None
    def original_warning(w,ref,scope,subject):
        code=w.code.value if hasattr(w.code,"value") else str(w.code)
        origin=OriginalDiagnostic(code=code,source=ref,scope=scope,subject=subject,context=canonical_json(w.context),
            severity=getattr(w,"severity",None),blocking=getattr(w,"blocking",None))
        original.append(origin)
        if scope=="HORIZON":suppressed["HORIZON_POLICY_NOT_PROJECTED_TO_EACH_WEEK"]+=1;return
        if code=="STRUCTURED_WORKOUT_NOT_APPLICABLE":
            suppressed["WORKOUT_NOT_APPLICABLE_REFERENCE_ONLY"]+=1;return
        if code=="PREFERRED_REST_DAY_UNAVAILABLE" and isinstance(w.context.get("weekdays"),str):
            emit("PREFERRED_FREE_DAY_UNMET","SOFT_PREFERENCE","week",{"weekdays":w.context["weekdays"]},
                (ref,),origins=(origin,),audience="REVIEW_CANDIDATE")
            return
        if code=="FREQUENCY_TARGET_CONSTRAINED":
            f=next((f for f in outcome.comparisons if f.name=="resolved_vs_assigned_frequency"),None)
            if f and f.target is not None and w.context.get("target")==f.target:
                if w.context.get("generated")==f.result and f.finding=="DIFFERENT":
                    emit("FREQUENCY_DIFFERENCE","FACTUAL_DIFFERENCE",f.subject,f.model_dump(mode="json",exclude={"sources"}),
                        (ref,ore)+f.sources,origins=(origin,),audience="REVIEW_CANDIDATE",limitations=("NOT_A_SPORTS_REGRESSION_OR_COMPENSATION_RECOMMENDATION",))
                    return
                if w.context.get("generated")!=f.result:
                    conflicts.append(DiagnosticConflict(identity=identity,kind="SOURCE_CONFLICT",subject="week",dimension="FREQUENCY_WARNING_RESULT",
                        values=(canonical_json(w.context),canonical_json(f.model_dump(mode="json",exclude={"sources"}))),evidence=(ref,ore),reason="SAME_TARGET_DIFFERENT_REPORTED_RESULT"))
        soft=code in {"PREFERRED_REST_DAY_UNAVAILABLE","PREFERRED_LONG_DAY_UNAVAILABLE","KEY_SESSION_SPACING_CONSTRAINT"}
        information=code in {"MISSING_PERFORMANCE_PROFILE","NO_TRAINING_HISTORY","TRAINING_STATUS_UNAVAILABLE","INSUFFICIENT_LOAD_HISTORY",
            "WEEKLY_LOAD_BASELINE_UNAVAILABLE","AVAILABILITY_CAP_UNKNOWN","STRENGTH_LOAD_BASELINE_UNAVAILABLE","LONG_SESSION_HISTORY_INSUFFICIENT","SESSION_LOAD_TARGET_UNAVAILABLE","PERFORMANCE_REFERENCE_UNAVAILABLE"}
        emit("EXISTING_POLICY_"+code,"SOFT_PREFERENCE" if soft else "INFORMATION_INSUFFICIENT" if information else "TECHNICAL",subject,
            {"code":code,"context":origin.context},(ref,),scope=scope,origins=(origin,),audience="REVIEW_CANDIDATE" if soft else "AUDIT_ONLY",
            limitations=("ORIGINAL_POLICY_REPORT_NOT_NEW_RULE_EVALUATION",))
    if artifact is not None and not candidate:
        for group,items in (("season_structure",artifact.season_structure.warnings),("weekly_budget_plan",artifact.weekly_budget_plan.warnings),("session_plan",artifact.session_plan.warnings)):
            for i,w in enumerate(items):original_warning(w,ar.model_copy(update={"path":f"{group}.warnings[{i}]"}),"HORIZON","artifact_horizon")
        if week is not None:
            offset=sum(len(w.sessions) for w in artifact.session_plan.weeks if w.week_start < identity.week_start)
            mapping={r.result_index:r.intent_id for r in outcome.sessions if r.result_index is not None}
            for j,item in enumerate(artifact.sessions[offset:offset+len(week.sessions)]):
                for i,w in enumerate(item.workout.warnings):
                    original_warning(w,ar.model_copy(update={"path":f"sessions[{offset+j}].workout.warnings[{i}]"}),"SESSION",mapping.get(j) or f"result:{j}")
    if week is not None and not candidate:
        for i,w in enumerate(week.warnings):original_warning(w,wr.model_copy(update={"path":f"warnings[{i}]"}),"WEEK","week")
    if candidate:suppressed["REFERENCE_PUBLIC_WARNINGS_NOT_TRANSFERRED_TO_CANDIDATE"]+=1
    if intent_shadow is not None:
        ir=bound("intent_shadow",intent_shadow)
        captured=next((w for w in intent_shadow.weeks if w.intent.week_start==identity.week_start),None)
        if ir is None or captured is None or candidate:suppressed["INTENT_COMPARISON_NOT_BOUND_TO_RESULT"]+=1
        else:
            for i,d in enumerate(captured.comparison.discrepancies):
                r=ir.model_copy(update={"path":f"weeks[{identity.week_start}].comparison.discrepancies[{i}]"})
                original.append(OriginalDiagnostic(code=d.code,source=r,scope="SESSION" if d.intent_id else "WEEK",subject=d.intent_id or d.sport or "week",context=canonical_json(d)))
                if d.code=="PREFERRED_FREE_DAY_MISS" and isinstance(d.actual,str):
                    emit("PREFERRED_FREE_DAY_UNMET","SOFT_PREFERENCE","week",{"weekdays":d.actual},(r,),audience="REVIEW_CANDIDATE")
                elif d.code=="PREFERRED_DAY_MISS":
                    emit("EXISTING_SOFT_"+d.code,"SOFT_PREFERENCE",d.intent_id or "week",d.model_dump(mode="json"),(r,),
                        scope="SESSION" if d.intent_id else "WEEK",audience="REVIEW_CANDIDATE")
                else:suppressed["LEGACY_DISCREPANCY_REFERENCED_NOT_REINTERPRETED"]+=1
    if search is not None:
        sr=bound("search_report",search)
        if sr is None or candidate:suppressed["SEARCH_NOT_BOUND_TO_RESULT"]+=1
        else:
            for i,a in enumerate(search.attempts):
                if a.week_start!=identity.week_start:continue
                r=sr.model_copy(update={"path":f"attempts[{i}]"})
                original.append(OriginalDiagnostic(code="SEARCH_"+a.outcome,source=r,scope="SEARCH_ATTEMPT",subject=a.attempt,
                    context=canonical_json({"termination":a.termination,"optimality":a.optimality,"cutoffs":a.limit_cutoffs,"input_quality":a.input_quality})))
                if a.limit_cutoffs:
                    emit("SEARCH_CUTOFF","SEARCH_LIMITATION",a.attempt,{"attempt":a.attempt,"input":a.constraint_context.input_week_fingerprint if a.constraint_context else None,
                        "cutoffs":a.limit_cutoffs,"node_limit":a.node_limit},(r,),scope="SEARCH_ATTEMPT",limitations=("NOT_INDIVIDUAL_CAUSAL_OR_GLOBAL_INFEASIBILITY_PROOF",))
                if a.input_quality=="INSUFFICIENT":emit("SEARCH_INPUT_INSUFFICIENT","INFORMATION_INSUFFICIENT",a.attempt,{"attempt":a.attempt},(r,),scope="SEARCH_ATTEMPT",coverage="UNAVAILABLE")
    if calendar_validation is not None:
        cr=bound("calendar_candidate",calendar_validation)
        if cr is None or identity.calendar=="EFFECTIVE":suppressed["CALENDAR_VALIDATION_NOT_BOUND"]+=1
        else:
            c=calendar_validation
            for i,reason in enumerate(c.reasons):
                original.append(OriginalDiagnostic(code=reason,source=cr.model_copy(update={"path":f"reasons[{i}]"}),scope="WEEK",subject="week",
                    context=canonical_json({"comparison_scope":c.comparison_scope,"search_limited":c.search_limited,"fallback_required":c.fallback_required})))
            emit("CANDIDATE_SCORE_COMPARISON","INFORMATIONAL","week",{"comparison":c.comparison,"scope":c.comparison_scope},(cr,),limitations=("SCORE_NOT_INTENT_SATISFACTION_OR_ACCEPTANCE",))
            for code in c.hard_conflicts:emit("CALENDAR_HARD_CONFLICT","HARD_CONSTRAINT","week",{"conflict":code},(cr,),limitations=("CHECKED_RULE_SCOPE_NOT_GLOBAL_INFEASIBILITY",))
            if c.not_evaluable:emit("CALENDAR_CONTEXT_INSUFFICIENT","INFORMATION_INSUFFICIENT","week",{"reasons":c.not_evaluable},(cr,),coverage="PARTIAL")
            if c.fallback_required:emit("CANDIDATE_FALLBACK_RETAINED","TECHNICAL","week",{"reasons":c.reasons},(cr,))
            if c.comparison=="BETTER" and c.not_evaluable:apparent("week","SCORE_VS_COVERAGE","BETTER_SCORE_DOES_NOT_COMPLETE_CONTEXT",(cr,))
    if strength_timing is not None:
        tr=bound("strength_timing_shadow",strength_timing)
        if tr is None or candidate or artifact is None or week is None:suppressed["STRENGTH_TIMING_NOT_BOUND"]+=1
        else:
            fps={p.workout.fingerprint for p in artifact.sessions if p.prescription.discipline=="strength" and identity.week_start<=p.prescription.date<=identity.week_end}
            selected=[r for r in strength_timing.evaluations if r.estimate.workout_fingerprint in fps]
            if any(r.estimate.athlete_id!=identity.athlete_id for r in selected):raise ValueError("STRENGTH_DIAGNOSTIC_ATHLETE_MISMATCH")
            counts=Counter(r.estimate.coverage for r in selected)
            if selected:original.append(OriginalDiagnostic(code="STRENGTH_TIMING_COVERAGE",source=tr,scope="WEEK",subject="week",context=canonical_json(dict(sorted(counts.items())))))
            if selected and any(r.estimate.coverage!="complete" for r in selected):
                emit("STRENGTH_TIMING_COVERAGE","ESTIMATION_UNCERTAINTY","week",dict(sorted(counts.items())),(tr,),coverage="PARTIAL",
                    limitations=("INTERNAL_TIMING_COVERAGE_NOT_EFFECTIVE_PLANNING_INCIDENT","LEGACY_DURATION_UNCHANGED"))
                if any(q.name=="assigned_duration" and q.state=="KNOWN" for q in evaluation.quantities):
                    apparent("week","PRESCRIBED_VS_INDEPENDENT_DURATION","KNOWN_LEGACY_PRESCRIPTION_DOES_NOT_COMPLETE_INDEPENDENT_TIMING",(er,tr))
    for (dimension,subject),items in claims.items():
        values=tuple(sorted({v for v,refs in items}))
        if len(values)>1:
            conflicts.append(DiagnosticConflict(identity=identity,kind="SOURCE_CONFLICT",subject=subject,dimension=dimension,values=values,
                evidence=_ordered(r for v,refs in items for r in refs),reason="INCOMPATIBLE_KNOWN_SOURCE_ASSERTIONS_NOT_RESOLVED"))
    merged,count,severity_conflicts=merge_notices(raw);conflicts.extend(severity_conflicts)
    conflicted={c.subject for c in conflicts if c.kind=="SOURCE_CONFLICT"}
    merged=tuple(n.model_copy(update={"audience":"AUDIT_ONLY","limitations":tuple(sorted(set(n.limitations+("CONFLICTING_SOURCES_REQUIRE_REVIEW",))))}) if n.subject in conflicted else n for n in merged)
    for c in conflicts:
        if c.kind=="SOURCE_CONFLICT":
            extra=make_notice(identity,"SOURCE_EVIDENCE_CONFLICT","TECHNICAL",c.subject,{"dimension":c.dimension,"values":c.values},c.evidence,
                reason="SOURCE_CONFLICT_NO_ARBITRARY_PRECEDENCE")
            merged+= (extra,)
    data=dict(identity=identity,evaluation_fingerprint=evaluation.fingerprint,outcome_fingerprint=outcome.fingerprint,load_fingerprint=load.fingerprint,
        original_diagnostics=tuple(sorted(set(original),key=canonical_json)),notices=tuple(sorted(merged,key=lambda n:n.identifier)),
        conflicts=tuple(sorted(set(conflicts),key=canonical_json)),suppressed=tuple(sorted(suppressed.items())),duplicate_evidence_merged=count,limitations=tuple(limits))
    return UnifiedDiagnostics(**data,fingerprint=context_fingerprint(dict(version=VERSION,**data)))
