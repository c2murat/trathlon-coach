"""Shadow conclusions from supplied evidence, never new planning evaluations."""
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.domains.planning.contracts import PlanningWarning, context_fingerprint
from app.domains.planning.unified_evaluation import VERSION as E_VERSION, SourceReference, assemble_week_evaluation
from app.domains.planning.intent_outcome import VERSION as O_VERSION, compare_values, reconcile_intent_outcome
from app.domains.planning.load_outcome import VERSION as L_VERSION, reconcile_load
from app.domains.planning.unified_diagnostics import (
    OriginalDiagnostic, generate_unified_diagnostics, make_notice, merge_notices,
)
from app.domains.planning.calendar_candidate_validation import validate_calendar_candidate
from app.domains.planning.strength_timing_policy import build_strength_temporal_policy_shadow
from tests.test_unified_evaluation import sample, evaluate, inventory
from tests.test_load_outcome import unassigned_case, known_artifact
from tests.test_calendar_candidate_validation import shifted

R1=SourceReference(source="synthetic_one",snapshot="0"*64,path="fact")
R2=SourceReference(source="synthetic_two",snapshot="1"*64,path="fact")


def reseal(model,version,fields,**updates):
    updated=model.model_copy(update=updates)
    return updated.model_copy(update={"fingerprint":context_fingerprint(dict(version=version,**updated.model_dump(mode="python",include=set(fields))))})


EF=("identity","sources","quantities","sessions","evaluations","missing","limitations")
OF=("identity","evaluation_fingerprint","comparisons","sessions","unassigned","existing_load_evaluations","context_evidence","limitations")
LF=("identity","evaluation_fingerprint","outcome_fingerprint","measures","comparisons","relations","sessions","duration_comparisons","limitations")


def triplet(sample,*,artifact=None,search=None,timing=None,shadow=None):
    a=artifact or sample[2];i=a.structural_planning.weeks[0].intent
    e=assemble_week_evaluation(a,a.plan_start,route="synthetic/effective",intent_shadow=shadow or sample[3],built=inventory(sample),search=search,strength_timing=timing)
    o=reconcile_intent_outcome(e,artifact=a,intent=i,search=search)
    l=reconcile_load(e,o,artifact=a,intent=i)
    return e,o,l


def empty_views(sample,*,facts=()):
    """Synthetic views with no supplied incident evidence, not a valid-plan claim."""
    e,o,l=triplet(sample)
    e=reseal(e,E_VERSION,EF,sessions=())
    o=reseal(o,O_VERSION,OF,evaluation_fingerprint=e.fingerprint,sessions=(),unassigned=(),comparisons=tuple(facts))
    l=reseal(l,L_VERSION,LF,evaluation_fingerprint=e.fingerprint,outcome_fingerprint=o.fingerprint,sessions=(),
             comparisons=(),relations=(),measures=(),duration_comparisons=())
    return e,o,l


def candidate_views(sample,*,hard=False,better=False):
    a=sample[2];w=a.session_plan.weeks[0];cw=w
    if hard:
        cw=w.model_copy(update={"sessions":tuple(shifted(s,w.sessions[0].date) if j<3 else s for j,s in enumerate(w.sessions))})
    c=validate_calendar_candidate(w,cw,sample[0],sample[1])
    if better:c=c.model_copy(update={"comparison":"BETTER"})
    e=evaluate(sample,calendar="EXPERIMENTAL_CANDIDATE",candidate=cw,calendar_validation=c)
    i=a.structural_planning.weeks[0].intent
    o=reconcile_intent_outcome(e,artifact=a,week=cw,intent=i,calendar_validation=c)
    l=reconcile_load(e,o,artifact=a,week=cw,intent=i)
    return e,o,l,c,cw


def with_week_warning(sample,warning):
    a=sample[2];w=a.session_plan.weeks[0].model_copy(update={"warnings":(warning,)})
    return a.model_copy(update={"session_plan":a.session_plan.model_copy(update={"weeks":(w,)+a.session_plan.weeks[1:]})})


def test_no_supplied_incident_evidence_can_produce_no_notices(sample):
    r=generate_unified_diagnostics(*empty_views(sample))
    assert not r.notices and "ABSENCE_OF_NOTICES_IS_NOT_VALIDITY_OR_GLOBAL_FEASIBILITY" in r.limitations


def test_checked_hard_conflict_not_new_blocking_policy(sample):
    e,o,l,c,w=candidate_views(sample,hard=True)
    assert c.hard_conflicts
    r=generate_unified_diagnostics(e,o,l,artifact=sample[2],week=w,calendar_validation=c)
    hard=[n for n in r.notices if n.category=="HARD_CONSTRAINT"]
    assert hard and all(n.severity is None and n.existing_blocking is None for n in hard)
    assert not r.acceptance_effect and not r.activation_authorized


def test_existing_soft_preference_severity_retained(sample):
    a=with_week_warning(sample,PlanningWarning(code="PREFERRED_REST_DAY_UNAVAILABLE",context={"weekdays":"0"}))
    r=generate_unified_diagnostics(*triplet(sample,artifact=a),artifact=a)
    n=next(n for n in r.notices if n.code=="PREFERRED_FREE_DAY_UNMET")
    assert n.category=="SOFT_PREFERENCE" and n.severity=="WARNING" and n.existing_blocking is False


def test_global_match_and_sport_difference_are_different_dimensions(sample):
    a=compare_values("week","resolved_vs_assigned_frequency","sessions",6,6,(R1,))
    b=compare_values("swimming","assigned_frequency","sessions",1,0,(R2,))
    r=generate_unified_diagnostics(*empty_views(sample,facts=(a,b)))
    assert any(n.code=="FREQUENCY_DIFFERENCE" for n in r.notices)
    assert any(c.kind=="APPARENT_DIMENSIONS" and c.dimension=="GLOBAL_VS_DISCIPLINE_FREQUENCY" for c in r.conflicts)
    assert not any(c.kind=="SOURCE_CONFLICT" for c in r.conflicts)


def test_not_built_is_one_semantic_fact_across_sources(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample,not_built=True)
    l=reconcile_load(e,o,artifact=a,intent=i)
    r=generate_unified_diagnostics(e,o,l)
    assert len([n for n in r.notices if n.code=="SESSION_NOT_BUILT" and n.subject==s.intent_id])==1


def test_swim_style_unassigned_event_is_one_notice_with_multiple_sources(sample,monkeypatch):
    e,o,a,i,b,receipt,s=unassigned_case(sample)
    l=reconcile_load(e,o,artifact=a,intent=i,built=b,unassigned_estimates=receipt)
    import app.domains.planning.prescribed_load as calc
    def forbidden(*args,**kwargs):raise AssertionError("generator cannot estimate")
    monkeypatch.setattr(calc,"estimate_prescribed_load",forbidden)
    before=l.model_dump_json()
    r=generate_unified_diagnostics(e,o,l)
    notices=[n for n in r.notices if n.code=="SESSION_UNASSIGNED" and n.subject==s.intent_id]
    assert len(notices)==1
    assert {ref.source for ref in notices[0].evidence}>={"unified_evaluation","intent_outcome","load_outcome","unassigned_estimates"}
    assert "NO_GLOBAL_INFEASIBILITY_OR_CAUSAL_LOAD_ATTRIBUTION" in notices[0].limitations
    assert before==l.model_dump_json() and r.duplicate_evidence_merged>=2


@pytest.mark.parametrize("name",["additional_assigned_sessions","assigned_frequency","nominal_duration"])
def test_factual_difference_has_no_invented_severity(sample,name):
    f=compare_values("week",name,"sessions",1,2,(R1,))
    r=generate_unified_diagnostics(*empty_views(sample,facts=(f,)))
    assert len(r.notices)==1 and r.notices[0].severity is None and r.notices[0].existing_blocking is None


def test_unknown_unassignment_reason_remains_unknown(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample)
    u=o.unassigned[0].model_copy(update={"raw_reason":None,"reason_kind":"UNKNOWN"})
    o=reseal(o,O_VERSION,OF,unassigned=(u,))
    l=reconcile_load(e,o,artifact=a,intent=i)
    r=generate_unified_diagnostics(e,o,l)
    n=next(n for n in r.notices if n.code=="SESSION_UNASSIGNED")
    assert '"reason_kind":"UNKNOWN"' in n.fact and '"raw_reason":null' in n.fact


def test_search_limit_is_not_infeasibility(sample):
    e,o,l=triplet(sample,search=sample[6])
    r=generate_unified_diagnostics(e,o,l,search=sample[6])
    rows=[n for n in r.notices if n.code=="SEARCH_CUTOFF"]
    assert rows and all(n.category=="SEARCH_LIMITATION" and n.severity is None for n in rows)
    assert all("NOT_INDIVIDUAL_CAUSAL_OR_GLOBAL_INFEASIBILITY_PROOF" in n.limitations for n in rows)


def test_load_difference_is_not_physiological_overload(sample):
    e,o,l=triplet(sample)
    from app.domains.planning.load_outcome import compare_load
    from tests.test_load_outcome import measure
    c=compare_load(measure(100,"BUDGET"),measure(120),name="budget_vs_assigned")
    l=reseal(l,L_VERSION,LF,comparisons=(c,),measures=(),relations=(),duration_comparisons=())
    r=generate_unified_diagnostics(e,o,l)
    n=next(n for n in r.notices if n.code=="LOAD_PLANNING_DIFFERENCE")
    assert n.category=="FACTUAL_DIFFERENCE" and n.severity is None
    assert "FACTUAL_LOAD_DIFFERENCE_IS_NOT_PHYSIOLOGICAL_OVERLOAD" in r.limitations


@pytest.mark.parametrize("coverage",["PARTIAL","UNAVAILABLE"])
def test_partial_or_incompatible_comparison_not_a_total_difference(sample,coverage):
    f=compare_values("week","volume","load_units",10,None,(R1,),coverage=coverage,reason="INCOMPATIBLE_METHODS")
    r=generate_unified_diagnostics(*empty_views(sample,facts=(f,)))
    assert r.notices[0].code=="COMPARISON_NOT_EVALUABLE" and r.notices[0].coverage==coverage


@pytest.mark.parametrize("target,result,coverage,count",[(None,0,None,1),(0,0,None,0),(None,None,"NOT_APPLICABLE",0)])
def test_unknown_zero_and_not_applicable_not_conflated(sample,target,result,coverage,count):
    f=compare_values("week","count","sessions",target,result,(R1,),coverage=coverage)
    r=generate_unified_diagnostics(*empty_views(sample,facts=(f,)))
    assert len(r.notices)==count


def test_equivalent_facts_merge_and_preserve_sources(sample):
    identity=evaluate(sample).identity
    a=make_notice(identity,"SAME","TECHNICAL","week",{"fact":1},(R1,))
    b=make_notice(identity,"SAME","TECHNICAL","week",{"fact":1},(R2,))
    rows,count,conflicts=merge_notices((a,b))
    assert count==1 and len(rows)==1 and set(rows[0].evidence)=={R1,R2} and not conflicts
    assert merge_notices((b,a))[0]==rows


def test_similar_text_is_not_semantic_equivalence(sample):
    i=evaluate(sample).identity
    a=make_notice(i,"SAME","TECHNICAL","week",{"fact":1},(R1,),reason="similar")
    b=make_notice(i,"SAME","TECHNICAL","week",{"fact":2},(R2,),reason="similar")
    assert len(merge_notices((a,b))[0])==2


@pytest.mark.parametrize("dimension",["session","week","athlete","candidate","route"])
def test_distinct_scopes_not_deduplicated(sample,dimension):
    i=evaluate(sample).identity;j=i;subject="one"
    if dimension=="session":subject="two"
    elif dimension=="week":j=i.model_copy(update={"week_start":i.week_start+timedelta(days=7)})
    elif dimension=="athlete":j=i.model_copy(update={"athlete_id":UUID(int=99)})
    elif dimension=="route":j=i.model_copy(update={"route":"another"})
    else:j=i.model_copy(update={"calendar":"EXPERIMENTAL_CANDIDATE"})
    a=make_notice(i,"SAME","TECHNICAL","one",1,(R1,))
    b=make_notice(j,"SAME","TECHNICAL",subject,1,(R2,))
    assert len(merge_notices((a,b))[0])==2


def test_conflicting_existing_severity_not_resolved_by_highest(sample):
    i=evaluate(sample).identity
    a=OriginalDiagnostic(code="source",source=R1,scope="WEEK",subject="week",context="{}",severity="WARNING",blocking=False)
    b=a.model_copy(update={"source":R2,"severity":"ERROR","blocking":True})
    rows,count,conflicts=merge_notices((make_notice(i,"SAME","TECHNICAL","week",1,(R1,),origins=(a,)),
        make_notice(i,"SAME","TECHNICAL","week",1,(R2,),origins=(b,))))
    assert rows[0].severity is None and rows[0].existing_blocking is None and len(rows[0].policy_origins)==2
    assert conflicts[0].kind=="SOURCE_CONFLICT"


def test_real_source_conflict_preserves_both_assertions(sample):
    e,o,l=triplet(sample)
    row=o.sessions[0].model_copy(update={"construction":"NOT_BUILT","satisfaction":"NOT_SATISFIED"})
    o=reseal(o,O_VERSION,OF,sessions=(row,)+o.sessions[1:])
    i=sample[2].structural_planning.weeks[0].intent;l=reconcile_load(e,o,artifact=sample[2],intent=i)
    r=generate_unified_diagnostics(e,o,l)
    assert any(c.kind=="SOURCE_CONFLICT" and c.dimension=="construction" for c in r.conflicts)
    assert any(n.code=="SOURCE_EVIDENCE_CONFLICT" for n in r.notices)
    assert all(n.audience=="AUDIT_ONLY" for n in r.notices if n.subject==row.intent_id)


def test_constructed_unassigned_dimensions_are_not_real_conflict(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample);l=reconcile_load(e,o,artifact=a,intent=i)
    r=generate_unified_diagnostics(e,o,l)
    assert any(c.kind=="APPARENT_DIMENSIONS" and c.dimension=="CONSTRUCTION_VS_PLACEMENT" for c in r.conflicts)
    assert not any(c.kind=="SOURCE_CONFLICT" for c in r.conflicts)


def test_better_score_and_insufficient_coverage_can_coexist(sample):
    e,o,l,c,w=candidate_views(sample,better=True)
    assert c.not_evaluable
    r=generate_unified_diagnostics(e,o,l,week=w,calendar_validation=c)
    assert {n.code for n in r.notices}>={"CANDIDATE_SCORE_COMPARISON","CALENDAR_CONTEXT_INSUFFICIENT","CANDIDATE_FALLBACK_RETAINED"}
    assert any(c.kind=="APPARENT_DIMENSIONS" and c.dimension=="SCORE_VS_COVERAGE" for c in r.conflicts)
    assert not r.activation_authorized


def test_candidate_does_not_inherit_public_warning_or_strength_evidence(sample):
    e,o,l,c,w=candidate_views(sample)
    r=generate_unified_diagnostics(e,o,l,artifact=sample[2],week=w,calendar_validation=c,
        search=sample[6],strength_timing=build_strength_temporal_policy_shadow(sample[0],sample[2]))
    assert not any(d.source.source in {"artifact","result_week","strength_timing_shadow"} for d in r.original_diagnostics)
    assert dict(r.suppressed)["REFERENCE_PUBLIC_WARNINGS_NOT_TRANSFERRED_TO_CANDIDATE"]==1
    assert not any(n.code.startswith("EXISTING_POLICY_") or n.code=="STRENGTH_TIMING_COVERAGE" for n in r.notices)


def test_strength_partial_aggregated_as_internal_week_limit(sample):
    policy=build_strength_temporal_policy_shadow(sample[0],sample[2]);before=sample[2].model_dump_json()
    r=generate_unified_diagnostics(*triplet(sample,timing=policy),artifact=sample[2],strength_timing=policy)
    notices=[n for n in r.notices if n.code=="STRENGTH_TIMING_COVERAGE"]
    assert len(notices)==1 and notices[0].audience=="AUDIT_ONLY" and notices[0].severity is None
    assert any(c.dimension=="PRESCRIBED_VS_INDEPENDENT_DURATION" and c.kind=="APPARENT_DIMENSIONS" for c in r.conflicts)
    assert before==sample[2].model_dump_json()


def test_invented_severity_rejected(sample):
    n=make_notice(evaluate(sample).identity,"FACT","FACTUAL_DIFFERENCE","week",1,(R1,))
    with pytest.raises(ValidationError,match="NOTICE_SEVERITY_REQUIRES"):
        type(n).model_validate(n.model_copy(update={"severity":"ERROR","existing_blocking":True}).model_dump())


def test_unsealed_or_cross_evaluation_core_sources_rejected(sample):
    e,o,l=triplet(sample)
    with pytest.raises(ValueError,match="UNSEALED_DIAGNOSTIC_SOURCE"):
        generate_unified_diagnostics(e,o,l.model_copy(update={"outcome_fingerprint":"0"*64}))


def test_unbound_optional_warning_source_not_used(sample):
    e,o,l=triplet(sample)
    a=sample[2].model_copy(update={"athlete_id":UUID(int=99)})
    r=generate_unified_diagnostics(e,o,l,artifact=a)
    assert not r.original_diagnostics and dict(r.suppressed)["ARTIFACT_NOT_BOUND"]==1


def test_generator_determinism_inmutability_no_new_evaluations(sample,monkeypatch):
    e,o,l=triplet(sample);before=(e.model_dump_json(),o.model_dump_json(),l.model_dump_json())
    import app.domains.planning.intent_outcome as io
    import app.domains.planning.load_outcome as lo
    def forbidden(*args,**kwargs):raise AssertionError("must reuse evaluations")
    monkeypatch.setattr(io,"reconcile_intent_outcome",forbidden);monkeypatch.setattr(lo,"reconcile_load",forbidden)
    a=generate_unified_diagnostics(e,o,l);b=generate_unified_diagnostics(e,o,l)
    assert a.model_dump_json()==b.model_dump_json() and before==(e.model_dump_json(),o.model_dump_json(),l.model_dump_json())
    with pytest.raises(ValidationError):a.acceptance_effect=True


def test_equivalent_rest_preference_sources_merge_with_original_severity(sample):
    from app.domains.planning.weekly_intent import ShadowDiscrepancy
    a=with_week_warning(sample,PlanningWarning(code="PREFERRED_REST_DAY_UNAVAILABLE",context={"weekdays":"0"}))
    shadow=sample[3];w=shadow.weeks[0]
    discrepancy=ShadowDiscrepancy(code="PREFERRED_FREE_DAY_MISS",kind="MISMATCH",actual="0",reason="synthetic existing comparison")
    w=w.model_copy(update={"comparison":w.comparison.model_copy(update={"discrepancies":w.comparison.discrepancies+(discrepancy,)})})
    shadow=shadow.model_copy(update={"weeks":(w,)+shadow.weeks[1:]})
    r=generate_unified_diagnostics(*triplet(sample,artifact=a,shadow=shadow),artifact=a,intent_shadow=shadow)
    rows=[n for n in r.notices if n.code=="PREFERRED_FREE_DAY_UNMET"]
    assert len(rows)==1 and rows[0].severity=="WARNING"
    assert {s.source for s in rows[0].evidence}>={"result_week","intent_shadow"}


def test_prioritary_unassigned_preserves_priority_without_new_blocking(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample);l=reconcile_load(e,o,artifact=a,intent=i)
    r=generate_unified_diagnostics(e,o,l)
    n=next(n for n in r.notices if n.code=="SESSION_UNASSIGNED")
    assert o.unassigned[0].priority in {"KEY","REQUIRED"}
    assert o.unassigned[0].priority in n.fact and n.existing_blocking is None


def test_stale_frequency_warning_is_source_conflict_not_arbitrary_choice(sample):
    a=with_week_warning(sample,PlanningWarning(code="FREQUENCY_TARGET_CONSTRAINED",context={"target":6,"generated":5}))
    r=generate_unified_diagnostics(*triplet(sample,artifact=a),artifact=a)
    assert any(c.kind=="SOURCE_CONFLICT" and c.dimension=="FREQUENCY_WARNING_RESULT" for c in r.conflicts)


def test_frequency_warning_and_same_comparison_merge_with_provenance(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample)
    w=a.session_plan.weeks[0].model_copy(update={"warnings":(PlanningWarning(code="FREQUENCY_TARGET_CONSTRAINED",context={"target":6,"generated":5}),)})
    a=a.model_copy(update={"session_plan":a.session_plan.model_copy(update={"weeks":(w,)+a.session_plan.weeks[1:]})})
    from app.domains.planning.weekly_intent import compare_weekly_intent
    sw=sample[3].weeks[0].model_copy(update={"comparison":compare_weekly_intent(i,w)})
    shadow=sample[3].model_copy(update={"weeks":(sw,)+sample[3].weeks[1:]})
    e=assemble_week_evaluation(a,w.week_start,route="synthetic",intent_shadow=shadow,built=b)
    o=reconcile_intent_outcome(e,artifact=a,intent=i);l=reconcile_load(e,o,artifact=a,intent=i)
    r=generate_unified_diagnostics(e,o,l,artifact=a)
    rows=[n for n in r.notices if n.code=="FREQUENCY_DIFFERENCE" and '"name":"resolved_vs_assigned_frequency"' in n.fact]
    assert len(rows)==1 and rows[0].severity=="WARNING" and rows[0].policy_origins


def test_assignment_match_and_partial_estimate_are_different_dimensions(sample):
    from tests.test_load_outcome import measure
    from app.domains.planning.load_outcome import compare_load
    e,o,l=empty_views(sample)
    match=compare_load(measure(100,"BUDGET"),measure(100),name="budget_vs_assigned")
    m=measure(None,"ESTIMATE",name="estimated_assigned",coverage="PARTIAL",known_subtotal=Decimal(20))
    l=reseal(l,L_VERSION,LF,comparisons=(match,),measures=(m,))
    r=generate_unified_diagnostics(e,o,l)
    assert any(c.kind=="APPARENT_DIMENSIONS" and c.dimension=="ASSIGNED_VS_ESTIMATED_LOAD" for c in r.conflicts)
    assert not any(c.kind=="SOURCE_CONFLICT" for c in r.conflicts)


def test_horizon_blocking_policy_is_reference_only_and_never_acceptance_effect(sample):
    a=sample[2];warning=PlanningWarning(code="NO_TRAINING_AVAILABILITY",severity="ERROR",blocking=True)
    a=a.model_copy(update={"season_structure":a.season_structure.model_copy(update={"warnings":(warning,)})})
    r=generate_unified_diagnostics(*triplet(sample,artifact=a),artifact=a)
    source=next(d for d in r.original_diagnostics if d.scope=="HORIZON" and d.code=="NO_TRAINING_AVAILABILITY")
    assert source.severity=="ERROR" and source.blocking is True
    assert not any(n.code=="EXISTING_POLICY_NO_TRAINING_AVAILABILITY" for n in r.notices)
    assert not r.acceptance_effect


def test_competition_workout_not_applicable_is_reference_only(known_artifact):
    a,_,_=known_artifact
    w=next(w for w in a.session_plan.weeks if any(s.discipline=="competition" for s in w.sessions))
    e=assemble_week_evaluation(a,w.week_start,route="synthetic/competition")
    o=reconcile_intent_outcome(e,artifact=a);l=reconcile_load(e,o,artifact=a)
    r=generate_unified_diagnostics(e,o,l,artifact=a)
    assert any(d.code=="STRUCTURED_WORKOUT_NOT_APPLICABLE" for d in r.original_diagnostics)
    assert not any(n.code=="EXISTING_POLICY_STRUCTURED_WORKOUT_NOT_APPLICABLE" for n in r.notices)
