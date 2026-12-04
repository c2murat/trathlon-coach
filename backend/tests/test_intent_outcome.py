"""Factual comparisons of bound sources, with no new matching/sports policy."""
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.intent_outcome import (
    compare_values,compare_datums,reconcile_intent_outcome,ProducerSessionLinks,IntentResultLink,
)
from app.domains.planning.unified_evaluation import EvaluationDatum,SourceReference,assemble_week_evaluation
from app.domains.planning.weekly_intent import UnplacedSessionIntent,compare_weekly_intent
from app.domains.planning.session_planning import SessionPriority,SessionPurpose,IntensityClass
from app.domains.planning.calendar_candidate_validation import validate_calendar_candidate
from app.domains.planning.strength_timing_policy import build_strength_temporal_policy_shadow
from tests.test_unified_evaluation import sample, evaluate, inventory


def reconcile(sample, evaluation=None, **kwargs):
    e = evaluation or evaluate(sample,intent_shadow=sample[3],built=inventory(sample))
    defaults = dict(artifact=sample[2],intent=sample[2].structural_planning.weeks[0].intent)
    defaults.update(kwargs)
    return reconcile_intent_outcome(e,**defaults)


def fact(report,name,subject="week"):
    return next(f for f in report.comparisons if f.name==name and f.subject==subject)


def synthetic_week(sample, sessions, *, unplaced=(), no_structure=False):
    a = sample[2];w = a.session_plan.weeks[0];old = a.structural_planning.weeks[0]
    nw = w.model_copy(update={"sessions":sessions})
    comparison = compare_weekly_intent(old.intent,nw)
    ids = tuple(o.intent_id for o in comparison.actual_placement if o.intent_id is not None)
    result = old.model_copy(update={"placed":len(ids),"placed_intent_ids":ids,"unplaced":unplaced})
    structural = None if no_structure else a.structural_planning.model_copy(update={"weeks":(result,)+a.structural_planning.weeks[1:]})
    pairs = []
    for s in sessions:
        original = next((p for p in a.sessions[:len(w.sessions)] if p.prescription is s),None)
        if original is None:
            original = next(p for p in a.sessions[:len(w.sessions)] if p.prescription.session_type==s.session_type)
        pairs.append(original.model_copy(update={"prescription":s}))
    artifact = a.model_copy(update={"load_reconciliation":None,"structural_planning":structural,
        "session_plan":a.session_plan.model_copy(update={"weeks":(nw,)+a.session_plan.weeks[1:]}),
        "sessions":tuple(pairs)+a.sessions[len(w.sessions):]})
    sw = sample[3].weeks[0].model_copy(update={"comparison":comparison})
    shadow = sample[3].model_copy(update={"weeks":(sw,)+sample[3].weeks[1:]})
    return artifact,nw,old.intent,shadow


def missing(sample, reason="NO_FEASIBLE_DAY_FOR_DURATION_COMPATIBILITY_AND_AVAILABILITY", *, no_build=False, weekly_cap=None,search=None):
    w = sample[2].session_plan.weeks[0];intent=sample[2].structural_planning.weeks[0].intent
    index = next(i for i,s in enumerate(w.sessions) if s.session_type.value=="RUN_LONG")
    desired = next(s for s in intent.session_intents if s.role=="RUN_LONG")
    a,nw,intent,shadow=synthetic_week(sample,w.sessions[:index]+w.sessions[index+1:],
        unplaced=(UnplacedSessionIntent(session=desired,reason=reason),))
    build = inventory(sample)
    if weekly_cap is not None:
        intent=intent.model_copy(update={"max_weekly_sessions":weekly_cap})
        st=a.structural_planning;sw=st.weeks[0]
        a=a.model_copy(update={"structural_planning":st.model_copy(update={"weeks":(sw.model_copy(update={"intent":intent}),)+st.weeks[1:]})})
        shadow=shadow.model_copy(update={"weeks":(shadow.weeks[0].model_copy(update={"intent":intent}),)+shadow.weeks[1:]})
        build=build.model_copy(update={"intent_snapshot":context_fingerprint(intent)})
    if no_build:build=build.model_copy(update={"records":tuple(r for r in build.records if r.intent_id!=desired.intent_id)})
    e=assemble_week_evaluation(a,nw.week_start,route="synthetic",intent_shadow=shadow,built=build,search=search)
    return e,a,nw,intent,desired


def test_fully_satisfied_is_only_planning_scope(sample):
    r = reconcile(sample)
    assert all(s.satisfaction=="SATISFIED" for s in r.sessions)
    assert fact(r,"resolved_vs_assigned_frequency").finding=="MATCH"
    assert "FACTUAL_PLANNING_COMPARISONS_NOT_OBSERVED_COMPLETION" in r.limitations
    assert not r.activation_authorized


@pytest.mark.parametrize("not_built,status",[(False,"PARTIALLY_SATISFIED"),(True,"NOT_SATISFIED")])
def test_built_unassigned_and_explicitly_not_built(sample,not_built,status):
    e,a,w,i,s=missing(sample,no_build=not_built)
    r=reconcile_intent_outcome(e,artifact=a,intent=i)
    row=next(row for row in r.sessions if row.intent_id==s.intent_id)
    assert row.satisfaction==status and row.placement=="UNASSIGNED"
    assert r.unassigned[0].priority==s.importance and r.unassigned[0].duration_minutes==s.target_duration_minutes
    assert fact(r,"resolved_vs_assigned_frequency").difference==-1
    assert fact(r,"assigned_frequency","running").difference==-1
    assert not r.unassigned[0].global_infeasibility_claimed


def test_additional_session_count_not_inferred_equivalence(sample):
    w=sample[2].session_plan.weeks[0]
    a,nw,i,shadow=synthetic_week(sample,w.sessions+(w.sessions[0],),no_structure=True)
    e=assemble_week_evaluation(a,nw.week_start,route="synthetic",intent_shadow=shadow)
    r=reconcile_intent_outcome(e,artifact=a,intent=i)
    assert fact(r,"additional_assigned_sessions").result==1
    assert fact(r,"resolved_vs_assigned_frequency").difference==1
    assert any(s.satisfaction=="AMBIGUOUS" for s in r.sessions)


def test_frequency_by_sport_counts_strength_and_doubles_separately(sample):
    r=reconcile(sample)
    assert fact(r,"assigned_frequency","strength").target==2
    assert sum(f.result for f in r.comparisons if f.name=="assigned_frequency")==6
    assert not any("brick" in f.name for f in r.comparisons)


@pytest.mark.parametrize("target,result,coverage,difference",[(None,0,"UNAVAILABLE",None),(0,0,"COMPLETE",0),(0,2,"COMPLETE",2)])
def test_unknown_zero_and_zero_denominator_no_percentage(target,result,coverage,difference):
    f=compare_values("week","frequency","sessions",target,result)
    assert f.coverage==coverage and f.difference==difference
    assert "percent" not in f.model_dump()


def test_incompatible_units_not_converted():
    s=SourceReference(source="synthetic",snapshot="0"*64,path="$")
    a=EvaluationDatum(name="a",semantic="TARGET",unit="minutes",state="KNOWN",value=10,source=s)
    b=EvaluationDatum(name="b",semantic="PRESCRIPTION",unit="sessions",state="KNOWN",value=10,source=s)
    f=compare_datums("week","volume",a,b)
    assert f.coverage=="UNAVAILABLE" and f.difference is None and "INCOMPATIBLE_UNITS" in f.reason


def test_partial_subtotal_not_total():
    f=compare_values("running","built_frequency","sessions",3,None,coverage="PARTIAL",known_result=2)
    assert f.result is None and f.known_result_subtotal==2 and f.difference is None


def test_not_applicable_reuses_7_1_semantics():
    s=SourceReference(source="synthetic",snapshot="0"*64,path="$")
    a=EvaluationDatum(name="a",semantic="TARGET",unit="minutes",state="UNKNOWN",value=None,source=s,reason="unknown")
    b=a.model_copy(update={"state":"NOT_APPLICABLE"})
    assert compare_datums("week","duration",a,b).coverage=="NOT_APPLICABLE"


@pytest.mark.parametrize("field,value",[("athlete_id",UUID(int=99)),("week_start",date(1999,1,1))])
def test_foreign_intent_is_not_used(sample,field,value):
    i=sample[2].structural_planning.weeks[0].intent.model_copy(update={field:value})
    r=reconcile(sample,intent=i)
    assert "INTENT_SOURCE_NOT_BOUND" in r.limitations
    assert all(s.satisfaction=="NOT_EVALUABLE" for s in r.sessions if s.intent_id)
    assert fact(r,"assigned_frequency","running").target is None


def test_wrong_result_snapshot_does_not_leak_values(sample):
    w=sample[2].session_plan.weeks[0].model_copy(update={"week_end":sample[2].plan_end+timedelta(days=7)})
    r=reconcile(sample,week=w)
    assert "RESULT_SOURCE_NOT_BOUND" in r.limitations
    assert fact(r,"assigned_frequency","running").result is None


@pytest.mark.parametrize("field,value",[("priority",SessionPriority.OPTIONAL),("purpose",SessionPurpose.RECOVERY),("intensity",IntensityClass.HARD)])
def test_verifiable_field_difference_is_not_called_sports_regression(sample,field,value):
    w=sample[2].session_plan.weeks[0];index=next(i for i,s in enumerate(w.sessions) if s.session_type.value=="RUN_LONG")
    changed=w.sessions[index].model_copy(update={field:value})
    a,nw,i,shadow=synthetic_week(sample,w.sessions[:index]+(changed,)+w.sessions[index+1:])
    e=assemble_week_evaluation(a,nw.week_start,route="synthetic",intent_shadow=shadow)
    r=reconcile_intent_outcome(e,artifact=a,intent=i)
    row=next(s for s in r.sessions if s.result_index==index)
    assert row.satisfaction=="PARTIALLY_SATISFIED"
    assert any(f.name==field and f.finding=="DIFFERENT" for f in row.comparisons)
    assert "NO_SPORTS_REGRESSION_CLAIM" in row.reason


def test_volume_and_duration_separate_by_sport(sample):
    r=reconcile(sample)
    assert all(f.unit=="minutes" for f in r.comparisons if f.name=="nominal_duration")
    assert {f.subject for f in r.comparisons if f.name=="nominal_duration"}=={"week","running","cycling","swimming","strength"}
    assert fact(r,"workout_volume_minutes").coverage=="UNAVAILABLE"


def test_ambiguous_lineage_is_not_rematched(sample):
    e=evaluate(sample)
    r=reconcile(sample,e)
    assert any(s.satisfaction=="AMBIGUOUS" for s in r.sessions)
    assert fact(r,"intended_vs_built_frequency").coverage=="UNAVAILABLE"


def test_explicit_producer_links_can_resolve_ambiguous_dates_without_matching(sample):
    e=evaluate(sample);i=sample[2].structural_planning.weeks[0].intent;w=sample[2].session_plan.weeks[0]
    observations=sample[3].weeks[0].comparison.actual_placement
    ids={row.intent_id for row in e.sessions if row.intent_id and row.result_index is None}
    pairs=[]
    for o in observations:
        if o.intent_id in ids:
            index=next(j for j,s in enumerate(w.sessions) if s.date==o.date and s.discipline==o.sport and s.session_type.value==o.role)
            pairs.append(IntentResultLink(intent_id=o.intent_id,result_index=index))
    links=ProducerSessionLinks(evaluation_fingerprint=e.fingerprint,identity=e.identity,producer="synthetic captured producer map",links=tuple(pairs))
    r=reconcile(sample,e,links=links)
    assert all(row.satisfaction=="SATISFIED" for row in r.sessions)


def test_duplicate_explicit_links_rejected(sample):
    e=evaluate(sample);key=sample[2].structural_planning.weeks[0].intent.session_intents[0].intent_id
    link=IntentResultLink(intent_id=key,result_index=0)
    links=ProducerSessionLinks(evaluation_fingerprint=e.fingerprint,identity=e.identity,producer="synthetic",links=(link,link))
    with pytest.raises(ValueError,match="DUPLICATE_PRODUCER_LINK"):reconcile(sample,e,links=links)


def test_foreign_route_links_not_applied(sample):
    e=evaluate(sample)
    links=ProducerSessionLinks(evaluation_fingerprint=e.fingerprint,identity=e.identity.model_copy(update={"route":"other"}),producer="synthetic",links=())
    assert "PRODUCER_LINKS_NOT_BOUND" in reconcile(sample,e,links=links).limitations


def test_local_discard_and_unknown_reason_are_not_global_proofs(sample):
    for reason,expected in [("NO_FEASIBLE_DAY_FOR_DURATION_COMPATIBILITY_AND_AVAILABILITY","LOCAL_DISCARD"),("UNSPECIFIED","UNKNOWN")]:
        e,a,w,i,s=missing(sample,reason)
        r=reconcile_intent_outcome(e,artifact=a,intent=i)
        assert r.unassigned[0].reason_kind==expected and not r.unassigned[0].global_infeasibility_claimed


def test_effective_and_candidate_are_separate_and_strength_legacy_untouched(sample):
    w=sample[2].session_plan.weeks[0];validation=validate_calendar_candidate(w,w,sample[0],sample[1])
    e=evaluate(sample,calendar="EXPERIMENTAL_CANDIDATE",candidate=w,calendar_validation=validation)
    before=sample[2].model_dump_json()
    policy=build_strength_temporal_policy_shadow(sample[0],sample[2])
    r=reconcile(sample,e,week=w,search=sample[6],calendar_validation=validation)
    assert "SEARCH_SOURCE_NOT_BOUND" in r.limitations
    assert all(s.construction=="UNKNOWN" for s in r.sessions)
    assert all(e.name!="estimated_load_vs_budget" or e.state=="NOT_EVALUABLE" for e in r.existing_load_evaluations)
    assert all(e.estimate.coverage=="partial" for e in policy.evaluations)
    assert before==sample[2].model_dump_json() and not r.activation_authorized


def test_determinism_inmutability_no_new_calculators(sample,monkeypatch):
    import app.domains.planning.prescribed_load as load
    def forbidden(*args,**kwargs):raise AssertionError("no new estimator")
    monkeypatch.setattr(load,"estimate_prescribed_load",forbidden)
    e=evaluate(sample,intent_shadow=sample[3]);before=e.model_dump_json()
    a=reconcile(sample,e);b=reconcile(sample,e)
    assert a.model_dump_json()==b.model_dump_json() and before==e.model_dump_json()
    with pytest.raises(ValidationError):a.activation_authorized=True


def test_modified_unsealed_evaluation_rejected(sample):
    e=evaluate(sample)
    with pytest.raises(ValueError,match="UNSEALED_UNIFIED_EVALUATION"):
        reconcile(sample,e.model_copy(update={"identity":e.identity.model_copy(update={"athlete_id":UUID(int=99)})}))


def test_known_hard_cap_is_scoped_not_global_infeasibility(sample):
    e,a,w,i,s=missing(sample,"MAX_WEEKLY_SESSIONS",weekly_cap=5)
    r=reconcile_intent_outcome(e,artifact=a,intent=i)
    assert r.unassigned[0].reason_kind=="HARD_CAP_PROVEN"
    assert not r.unassigned[0].global_infeasibility_claimed


@pytest.mark.parametrize("kind",["limited","insufficient"])
def test_bound_search_cutoff_or_insufficient_input_not_global_proof(sample,kind):
    report=sample[6];d=next(a for a in report.attempts if a.week_start==sample[2].plan_start)
    updates={"limit_cutoffs":1,"branch_assignments":d.states_visited,"branch_attempts":d.states_visited+sum(x.count for x in d.branch_rejections),
             "termination":"NODE_LIMIT","node_threshold_reached":True} if kind=="limited" else {
                 "input_quality":"INSUFFICIENT","limit_cutoffs":0,"branch_assignments":d.states_visited-1,
                 "branch_attempts":d.states_visited-1+sum(x.count for x in d.branch_rejections),
                 "termination":"EXHAUSTED_CHECKED_MODEL","node_threshold_reached":False}
    d=type(d).model_validate(d.model_copy(update=updates).model_dump())
    report=report.model_copy(update={"attempts":(d,)})
    e,a,w,i,s=missing(sample,"UNSPECIFIED",search=report)
    r=reconcile_intent_outcome(e,artifact=a,intent=i,search=report)
    assert r.unassigned[0].reason_kind==("SEARCH_LIMIT" if kind=="limited" else "INSUFFICIENT_CONTEXT")
    assert not r.unassigned[0].global_infeasibility_claimed


def test_equal_global_frequency_can_hide_sport_difference_without_substitution_claim(sample):
    w=sample[2].session_plan.weeks[0];index=next(j for j,s in enumerate(w.sessions) if s.session_type.value=="RUN_LONG")
    bike=next(s for s in w.sessions if s.discipline=="cycling")
    a,nw,i,shadow=synthetic_week(sample,w.sessions[:index]+(bike,)+w.sessions[index+1:],no_structure=True)
    e=assemble_week_evaluation(a,nw.week_start,route="synthetic",intent_shadow=shadow)
    r=reconcile_intent_outcome(e,artifact=a,intent=i)
    assert fact(r,"resolved_vs_assigned_frequency").finding=="MATCH"
    assert fact(r,"assigned_frequency","running").difference==-1
    assert fact(r,"assigned_frequency","cycling").difference==1


def test_actual_double_is_two_sessions_without_combined_workout(sample):
    w=sample[2].session_plan.weeks[0];swim=next(s for s in w.sessions if s.discipline=="swimming")
    index=next(j for j,s in enumerate(w.sessions) if s.discipline=="strength")
    shifted=w.sessions[index].model_copy(update={"date":swim.date})
    a,nw,i,shadow=synthetic_week(sample,w.sessions[:index]+(shifted,)+w.sessions[index+1:])
    e=assemble_week_evaluation(a,nw.week_start,route="synthetic",intent_shadow=shadow)
    r=reconcile_intent_outcome(e,artifact=a,intent=i)
    assert len({s.date for s in nw.sessions})<len(nw.sessions)
    assert fact(r,"resolved_vs_assigned_frequency").result==6
    assert sum(s.result_index is not None for s in r.sessions)==6


def test_partial_difference_cannot_be_forged_as_total():
    f=compare_values("week","duration","minutes",10,None,coverage="PARTIAL",known_result=5)
    with pytest.raises(ValidationError,match="INCOMPLETE_COMPARISON"):
        type(f).model_validate(f.model_copy(update={"difference":Decimal(-5)}).model_dump())
