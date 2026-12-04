"""Bound load evidence, common-scale arithmetic and uncertainty, never decisions."""
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.unified_evaluation import SourceReference, assemble_week_evaluation
from app.domains.planning.intent_outcome import reconcile_intent_outcome
from app.domains.planning.load_outcome import (
    SCALE, LoadMeasure, ArithmeticRelation, UnassignedLoadEvidence, SuppliedWorkoutLoad,
    aggregate, compare_load, declared, estimate_measure, reconcile_load,
)
from app.domains.planning.prescribed_load import estimate_prescribed_load
from app.domains.planning.strength_timing_policy import build_strength_temporal_policy_shadow
from tests.test_unified_evaluation import sample, evaluate, inventory
from tests.test_intent_outcome import missing
from tests.test_planning_preview_artifact import artifact as legacy_artifact
from tests.test_prescribed_load import power_workout
from tests.test_session_planning import with_running_frequency
from tests.test_weekly_budget import context

REF=SourceReference(source="synthetic",snapshot="0"*64,path="$")


def measure(value,semantic="ASSIGNED",**updates):
    return declared("week","synthetic",semantic,Decimal(str(value)) if value is not None else None,(REF,)).model_copy(update=updates)


def get(report,name,subject="week"):
    return next(m for m in report.measures if m.name==name and m.subject==subject)


def joined(sample,**kwargs):
    e=evaluate(sample,intent_shadow=sample[3],built=inventory(sample))
    intent=sample[2].structural_planning.weeks[0].intent
    o=reconcile_intent_outcome(e,artifact=sample[2],intent=intent)
    args=dict(artifact=sample[2],intent=intent);args.update(kwargs)
    return reconcile_load(e,o,**args)


@pytest.mark.parametrize("left,right,delta",[(100,100,0),(100,80,-20),(100,120,20)])
def test_budget_vs_assignment(left,right,delta):
    c=compare_load(measure(left,"BUDGET"),measure(right),name="budget_vs_assigned")
    assert c.fact.difference==delta and c.absolute_difference==abs(delta)
    assert c.relative_difference_percent==delta


@pytest.mark.parametrize("estimated,delta",[(70,-30),(130,30)])
def test_assigned_vs_estimate(estimated,delta):
    c=compare_load(measure(100),measure(estimated,"ESTIMATE"),name="assigned_vs_estimated")
    assert c.fact.difference==delta


def test_arithmetic_complete_and_unexplained_residue_are_not_causal():
    r=ArithmeticRelation(subject="week",name="identity",left=Decimal(30),parts=(Decimal(10),Decimal(20)),residual=0,sources=(REF,))
    assert r.residual==0 and not r.causal_claimed
    residual=ArithmeticRelation(subject="week",name="target_gap",left=Decimal(30),parts=(Decimal(10),),residual=20,sources=(REF,))
    assert residual.residual==20 and not residual.causal_claimed


def test_partial_is_not_total_and_no_midpoint_created():
    source=estimate_prescribed_load(power_workout())
    partial=source.model_copy(update={"coverage":"PARTIAL"})
    m=estimate_measure("session",partial,(REF,))
    assert m.value is None and m.known_subtotal==source.known_subtotal and m.minimum is None
    c=compare_load(measure(100,subject="session"),m,name="partial")
    assert c.fact.coverage=="PARTIAL" and c.fact.difference is None and c.relative_difference_percent is None


def test_explicit_zero_distinct_from_unknown():
    assert measure(0).coverage=="COMPLETE" and measure(0).value==0
    assert measure(None).coverage=="UNAVAILABLE" and measure(None).value is None
    assert compare_load(measure(None),measure(0),name="unknown").fact.difference is None


@pytest.mark.parametrize("value",[0,20])
def test_zero_denominator_never_produces_percentage(value):
    c=compare_load(measure(0,"BUDGET"),measure(value),name="zero")
    assert c.fact.difference==value and c.relative_difference_percent is None


@pytest.mark.parametrize("damage,reason",[({"unit":"minutes"},"INCOMPATIBLE_UNITS"),
    ({"method_family":"unrelated"},"INCOMPATIBLE_METHOD_FAMILIES"),({"sources":()},"INSUFFICIENT_PROVENANCE"),
    ({"subject":"other_week"},"INCOMPATIBLE_COMPARISON_SCOPE"),
    ({"sources":(SourceReference(source="synthetic",snapshot="1"*64,path="$"),)},"NO_COMMON_SOURCE_BINDING")])
def test_incompatible_or_unsourced_numbers_not_compared(damage,reason):
    c=compare_load(measure(20),measure(30,**damage),name="invalid")
    assert c.fact.coverage=="UNAVAILABLE" and c.fact.reason==reason


def test_existing_methods_share_only_existing_planning_scale():
    a=estimate_measure("bike",estimate_prescribed_load(power_workout()),(REF,))
    b=a.model_copy(update={"subject":"strength","methods":("strength_rpe",),"quality":"LOW"})
    total=aggregate("week","estimated_assigned","ESTIMATE",(a,b),(REF,))
    assert total.value==a.value+b.value and total.quality=="LOW"
    assert total.methods==("cycling_power","strength_rpe")
    assert compare_load(measure(100,"BUDGET"),total,name="mixed").fact.coverage=="COMPLETE"


@pytest.mark.parametrize("updates",[{"algorithm_version":"unknown"},{"methods":("arbitrary_score",)},{"method":"new_midpoint"}])
def test_unknown_estimation_method_not_accepted(updates):
    m=estimate_measure("session",estimate_prescribed_load(power_workout()).model_copy(update=updates),(REF,))
    assert m.value is None and m.coverage=="UNAVAILABLE" and m.reason=="UNSUPPORTED_ESTIMATE_VERSION_OR_METHOD"


def test_interval_is_existing_interval_not_statistical_confidence():
    source=estimate_prescribed_load(power_workout());m=estimate_measure("session",source,(REF,))
    assert (m.minimum,m.value,m.maximum)==(source.minimum,source.value,source.maximum)
    assert m.quality==source.quality
    total=aggregate("week","sum","ESTIMATE",(m,m.model_copy(update={"subject":"other_session"})),(REF,))
    assert total.minimum==m.minimum*2 and total.maximum==m.maximum*2


def test_unavailable_estimate_does_not_invent_zero():
    m=estimate_measure("session",estimate_prescribed_load(None),(REF,))
    assert m.value is None and m.known_subtotal is None and m.coverage=="UNAVAILABLE"
    absent=aggregate("week","constructed","ESTIMATE",(),(REF,),scope_complete=False)
    assert absent.value is None and absent.known_subtotal is None and absent.coverage=="UNAVAILABLE"


@pytest.fixture(scope="module")
def known_artifact():
    ctx=context(windows=with_running_frequency())
    ctx=ctx.model_copy(update={"performance":ctx.performance.model_copy(update={"running_threshold_pace_seconds_per_km":Decimal(300)})})
    a=legacy_artifact(ctx)
    e=assemble_week_evaluation(a,a.plan_start,route="synthetic/legacy")
    o=reconcile_intent_outcome(e,artifact=a)
    return a,e,o


def test_reuses_already_calculated_loads_without_estimators(known_artifact,monkeypatch):
    a,e,o=known_artifact
    import app.domains.planning.prescribed_load as load
    def forbidden(*args,**kwargs):raise AssertionError("pure adapter cannot estimate")
    monkeypatch.setattr(load,"estimate_prescribed_load",forbidden)
    r=reconcile_load(e,o,artifact=a)
    assert get(r,"assigned").value==a.load_reconciliation.weeks[0].allocated_total
    assert get(r,"estimated_assigned").value==a.load_reconciliation.weeks[0].prescribed_estimated_total
    rel=next(x for x in r.relations if x.name=="estimated_minus_budget_identity" and x.subject=="week")
    assert rel.residual==0 and not rel.causal_claimed


def test_wrong_outcome_identity_rejected(sample):
    e=evaluate(sample,intent_shadow=sample[3]);o=reconcile_intent_outcome(e,artifact=sample[2])
    with pytest.raises(ValueError,match="UNSEALED"):
        reconcile_load(e,o.model_copy(update={"identity":o.identity.model_copy(update={"athlete_id":UUID(int=99)})}))


@pytest.mark.parametrize("which",["athlete","week","revision"])
def test_unbound_sources_not_mixed(sample,which):
    a=sample[2]
    if which=="athlete":a=a.model_copy(update={"athlete_id":UUID(int=99)})
    elif which=="revision":a=a.model_copy(update={"load_reconciliation":None})
    else:
        r=joined(sample,week=a.session_plan.weeks[0].model_copy(update={"week_start":a.plan_start+timedelta(days=7)}))
        assert "RESULT_NOT_BOUND" in r.limitations and get(r,"assigned").value is None
        return
    r=joined(sample,artifact=a)
    assert "ARTIFACT_NOT_BOUND" in r.limitations and get(r,"estimated_assigned").value is None


def unassigned_case(sample,*,supply=True,not_built=False):
    e,a,w,i,s=missing(sample,no_build=not_built)
    o=reconcile_intent_outcome(e,artifact=a,intent=i)
    build=inventory(sample)
    receipt=None
    if supply and not not_built:
        draft=next(r.workout for r in build.records if r.intent_id==s.intent_id)
        receipt=UnassignedLoadEvidence(identity=e.identity,evaluation_fingerprint=e.fingerprint,outcome_fingerprint=o.fingerprint,
            build_snapshot=context_fingerprint(build),records=(SuppliedWorkoutLoad(intent_id=s.intent_id,workout_fingerprint=draft.fingerprint,
                workout_snapshot=context_fingerprint(draft),estimate=estimate_prescribed_load(draft.definition)),))
    return e,o,a,i,build,receipt,s


def test_constructed_unassigned_load_is_supplied_once_and_separate_from_assignment(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample)
    r=reconcile_load(e,o,artifact=a,intent=i,built=b,unassigned_estimates=receipt)
    row=next(row for row in r.sessions if row.intent_id==s.intent_id)
    assert row.placement=="UNASSIGNED" and row.assigned.value is None
    original=receipt.records[0].estimate
    assert row.estimate.value==(original.value if original.coverage=="COMPLETE" else None)
    assert row.estimate.known_subtotal==original.known_subtotal
    assert get(r,"estimated_built_unassigned").value==row.estimate.value
    assert len([row for row in r.sessions if row.intent_id==s.intent_id])==1


def test_unassigned_without_estimate_stays_partial_or_unavailable(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample,supply=False)
    r=reconcile_load(e,o,artifact=a,intent=i)
    assert get(r,"estimated_built_unassigned").value is None
    assert get(r,"estimated_constructed").value is None
    assert next(row for row in r.sessions if row.intent_id==s.intent_id).estimate.value is None


def test_not_constructed_has_no_workout_estimate_and_no_new_duration(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample,not_built=True)
    r=reconcile_load(e,o,artifact=a,intent=i)
    row=next(row for row in r.sessions if row.intent_id==s.intent_id)
    assert row.construction=="NOT_BUILT" and row.estimate.coverage=="NOT_APPLICABLE" and row.estimate.value is None
    assert get(r,"not_built_target").aggregation_role=="OVERLAPPING_VIEW"


def test_duplicate_unassigned_receipt_cannot_double_count(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample)
    with pytest.raises(ValueError,match="DUPLICATE_UNASSIGNED_ESTIMATE"):
        reconcile_load(e,o,artifact=a,intent=i,built=b,unassigned_estimates=receipt.model_copy(update={"records":receipt.records*2}))


def test_wrong_unassigned_snapshot_never_used(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample)
    r=reconcile_load(e,o,artifact=a,intent=i,built=b,unassigned_estimates=receipt.model_copy(update={"outcome_fingerprint":"0"*64}))
    assert "UNASSIGNED_ESTIMATES_NOT_BOUND" in r.limitations and get(r,"estimated_built_unassigned").value is None


def test_ambiguous_lineage_does_not_produce_complete_construction(sample):
    e=evaluate(sample);i=sample[2].structural_planning.weeks[0].intent;o=reconcile_intent_outcome(e,artifact=sample[2],intent=i)
    r=reconcile_load(e,o,artifact=sample[2],intent=i)
    assert get(r,"estimated_constructed").value is None


def test_candidate_does_not_inherit_effective_estimates(sample):
    from app.domains.planning.calendar_candidate_validation import validate_calendar_candidate
    w=sample[2].session_plan.weeks[0];c=validate_calendar_candidate(w,w,sample[0],sample[1])
    e=evaluate(sample,calendar="EXPERIMENTAL_CANDIDATE",candidate=w,calendar_validation=c)
    i=sample[2].structural_planning.weeks[0].intent;o=reconcile_intent_outcome(e,artifact=sample[2],week=w,intent=i,calendar_validation=c)
    r=reconcile_load(e,o,artifact=sample[2],intent=i,week=w)
    assert get(r,"estimated_assigned").value is None and get(r,"estimated_constructed").value is None
    assert all(row.construction=="UNKNOWN" for row in r.sessions) and not r.activation_authorized


def test_load_per_sport_not_volume_or_brick(sample):
    r=joined(sample)
    assert {m.subject for m in r.measures} >= {"week","running","cycling","swimming","strength"}
    assert all(m.unit=="load_units" for m in r.measures)
    assert all(f.unit=="minutes" for f in r.duration_comparisons)
    assert len({s.result_index for s in r.sessions if s.result_index is not None})==6


def test_observed_is_unknown_not_inferred_from_legacy(sample):
    r=joined(sample)
    assert get(r,"observed_load").value is None
    assert compare_load(measure(100,"OBSERVED"),measure(100),name="observed").fact.coverage=="UNAVAILABLE"


def test_strength_partial_legacy_and_determinism_inmutability(sample):
    before=sample[2].model_dump_json();policy=build_strength_temporal_policy_shadow(sample[0],sample[2])
    a=joined(sample);b=joined(sample)
    assert all(e.estimate.coverage=="partial" for e in policy.evaluations)
    assert a.model_dump_json()==b.model_dump_json() and before==sample[2].model_dump_json()
    with pytest.raises(ValidationError):a.activation_authorized=True


def test_invalid_residual_is_rejected():
    with pytest.raises(ValidationError,match="INVALID_ARITHMETIC_RESIDUAL"):
        ArithmeticRelation(subject="week",name="bad",left=10,parts=(Decimal(3),),residual=0,sources=(REF,))


def test_incompatible_components_not_summed():
    result=aggregate("week","sum","ESTIMATE",(measure(10),measure(10,subject="other_session",method_family="other")),(REF,))
    assert result.value is None and result.known_subtotal is None


def test_precision_only_rounds_final_percentage():
    c=compare_load(measure("3.001","BUDGET"),measure("3.002"),name="precision")
    assert c.fact.difference==Decimal("0.001") and c.absolute_difference==Decimal("0.001")
    assert c.relative_difference_percent==Decimal("0.03")


def test_wrong_supplemental_workout_identity_rejected(sample):
    e,o,a,i,b,receipt,s=unassigned_case(sample)
    bad=receipt.records[0].model_copy(update={"workout_snapshot":"0"*64})
    with pytest.raises(ValueError,match="UNASSIGNED_WORKOUT_ESTIMATE_BINDING"):
        reconcile_load(e,o,artifact=a,intent=i,built=b,unassigned_estimates=receipt.model_copy(update={"records":(bad,)}))


def test_partial_components_keep_only_disjoint_known_subtotal():
    one=measure(10,"ESTIMATE")
    missing=measure(None,"ESTIMATE",subject="other_session")
    total=aggregate("week","sum","ESTIMATE",(one,missing),(REF,))
    assert total.coverage=="PARTIAL" and total.value is None and total.known_subtotal==10
    assert compare_load(measure(100,"BUDGET"),total,name="partial").fact.difference is None


def test_existing_load_and_duration_references_retained(sample):
    e=evaluate(sample,intent_shadow=sample[3]);i=sample[2].structural_planning.weeks[0].intent
    o=reconcile_intent_outcome(e,artifact=sample[2],intent=i)
    r=reconcile_load(e,o,artifact=sample[2],intent=i)
    assert r.duration_comparisons==tuple(f for f in o.comparisons if f.name in {"nominal_duration","workout_volume_minutes"})
    assert r.identity==o.identity==e.identity


def test_same_component_cannot_be_counted_twice():
    m=measure(10,"ESTIMATE")
    with pytest.raises(ValueError,match="DUPLICATE_LOAD_COMPONENT"):
        aggregate("week","sum","ESTIMATE",(m,m),(REF,))
