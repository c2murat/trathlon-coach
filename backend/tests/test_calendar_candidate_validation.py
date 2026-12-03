"""Read-only validation, relevant coverage and no activation authority."""
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID

import pytest
from app.domains.planning.calendar_candidate_validation import (
    capture_calendar_candidate_validation, validate_calendar_candidate,
)
from app.domains.planning.calendar_coordination import (
    capture_calendar_coordination, coordinate_week, observe_generated_horizon,
)
from app.domains.planning.session_planning import SessionPlacementDecision
from tests.test_weekly_distribution import sample, fixture_week
from tests.test_calendar_coordination import known
from tests.test_calendar_search_evolution import scored_assignments


def shifted(session,day):
    original=session.placement.context.get('original_date',session.date.isoformat())
    return session.model_copy(update={'date':day,'placement':SessionPlacementDecision(code='WEEKLY_STRUCTURAL_DISTRIBUTION',context={'original_date':original,'distributed_date':day.isoformat()})})


def ranked(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY','BIKE_LONG'],[0,1,3])
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'flexible':False,'key_session':True}),w.sessions[1].model_copy(update={'key_session':True}))})
    candidate,_=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    return ctx,w,candidate,cfg


@pytest.mark.parametrize('which',['equal','better','worse'])
def test_score_order_uses_existing_policy_and_is_separate_from_activation(sample,which):
    ctx,w,candidate,cfg=ranked(sample)
    a,b=(w,w) if which=='equal' else (w,candidate) if which=='better' else (candidate,w)
    d=validate_calendar_candidate(a,b,ctx,cfg,boundaries=known(w,ctx))
    assert d.comparison==which.upper()
    assert d.ready_for_reconciliation_review==(which!='worse')
    assert not d.activation_authorized and d.planning_intent_and_load=='NOT_RECONCILED_STAGE_7'


@pytest.mark.parametrize('damage',['lost','extra','duplicate','fixed','duration','load','anchor'])
def test_integrity_errors_always_require_fallback(sample,damage):
    ctx,w,candidate,cfg=ranked(sample);rows=list(candidate.sessions)
    if damage=='lost':rows.pop()
    elif damage=='extra':rows.append(rows[-1])
    elif damage=='duplicate':rows[1]=rows[0]
    elif damage=='fixed':rows[0]=shifted(rows[0],rows[0].date+timedelta(days=1))
    elif damage=='duration':rows[-1]=rows[-1].model_copy(update={'target_duration_minutes':31})
    elif damage=='load':rows[-1]=rows[-1].model_copy(update={'target_load':None,'load_floor':None,'load_ceiling':None})
    else:rows[-1]=rows[-1].model_copy(update={'placement':rows[-1].placement.model_copy(update={'context':{'original_date':'2000-01-01','distributed_date':rows[-1].date.isoformat()}})})
    bad=candidate.model_copy(update={'sessions':tuple(rows)})
    d=validate_calendar_candidate(w,bad,ctx,cfg,boundaries=known(w,ctx))
    assert d.integrity_issues and d.fallback_required and not d.ready_for_reconciliation_review


def test_better_score_cannot_compensate_hard_minutes_conflict(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_LONG'],[0,2])
    ctx=ctx.model_copy(update={'preferences':ctx.preferences.model_copy(update={'preferred_long_run_day':0,'availability_slots':(ctx.preferences.availability_slots[0].model_copy(update={'available_minutes':20}),ctx.preferences.availability_slots[1])})})
    reference=w.model_copy(update={'sessions':(shifted(w.sessions[0],w.week_start+timedelta(days=2)),)})
    d=validate_calendar_candidate(reference,w,ctx,cfg,boundaries=known(w,ctx))
    assert d.comparison=='BETTER' and 'DAILY_MINUTES' in d.hard_conflicts
    assert d.fallback_required and not d.ready_for_reconciliation_review


@pytest.mark.parametrize('side',[0,1])
@pytest.mark.parametrize('coverage',['UNKNOWN','PARTIAL'])
def test_relevant_unknown_or_partial_boundary_prevents_certification(sample,side,coverage):
    ctx,w,candidate,cfg=ranked(sample);bs=list(known(w,ctx));bs[side]=bs[side].model_copy(update={'coverage':coverage})
    d=validate_calendar_candidate(w,candidate,ctx,cfg,boundaries=bs)
    assert d.comparison=='BETTER' and d.comparison_scope=='KNOWN_ROWS_ONLY'
    assert d.coverage[side].boundary.coverage==coverage and d.coverage[side].sufficiency=='INSUFFICIENT'
    assert d.not_evaluable and d.fallback_required


def test_unknown_exterior_not_required_for_fixed_non_long_or_empty_calendar(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0]);w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'flexible':False}),)})
    for week in (w,w.model_copy(update={'sessions':()})):
        d=validate_calendar_candidate(week,week,ctx,cfg)
        assert all(c.boundary.coverage=='UNKNOWN' and c.sufficiency=='NOT_REQUIRED' for c in d.coverage)
        assert d.ready_for_reconciliation_review and not d.activation_authorized


def test_known_empty_is_explicit_and_sufficient_for_relevant_rules(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_LONG'],[0,2])
    d=validate_calendar_candidate(w,w,ctx,cfg,boundaries=known(w,ctx))
    assert all(c.boundary.coverage=='KNOWN_EMPTY' and c.sufficiency in {'SUFFICIENT_FOR_CHECKED_RULES','NOT_REQUIRED'} for c in d.coverage)
    assert d.coverage[0].sufficiency=='SUFFICIENT_FOR_CHECKED_RULES'
    assert d.ready_for_reconciliation_review


def test_required_window_larger_than_snapshot_is_not_certified(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_LONG'],[0]);cfg=cfg.model_copy(update={'minimum_same_long_spacing_days':10})
    d=validate_calendar_candidate(w,w,ctx,cfg,boundaries=known(w,ctx))
    assert d.coverage[0].outside_snapshot_dates and d.fallback_required


def test_unknown_local_duration_not_zero(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0]);w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'target_duration_minutes':None}),)})
    d=validate_calendar_candidate(w,w,ctx,cfg,boundaries=known(w,ctx))
    assert 'CANDIDATE_DURATION_UNKNOWN' in d.not_evaluable and d.fallback_required


@pytest.mark.parametrize('state',['limited','no_witness'])
def test_search_limits_or_missing_witness_preserve_fallback(sample,state):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0])
    search=SimpleNamespace(limit_cutoffs=1 if state=='limited' else 0,outcome='WITNESS_IN_CHECKED_MODEL' if state=='limited' else 'NO_WITNESS_IN_CHECKED_MODEL')
    d=validate_calendar_candidate(w,w,ctx,cfg,boundaries=known(w,ctx),search=search)
    assert d.fallback_required and not d.ready_for_reconciliation_review


def test_athlete_and_goal_scope_rejected_without_fetching_data(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0]);bs=known(w,ctx)
    with pytest.raises(ValueError):validate_calendar_candidate(w,w,ctx,cfg,boundaries=(bs[0].model_copy(update={'athlete_id':UUID(int=99)}),bs[1]))
    bad=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'related_goal_ids':(UUID(int=999),)}),)})
    with pytest.raises(ValueError):validate_calendar_candidate(w,bad,ctx,cfg,boundaries=bs)


def test_validation_does_not_run_another_search_or_repair(sample,monkeypatch):
    from app.domains.planning import weekly_distribution as wd
    ctx,w,candidate,cfg=ranked(sample)
    def fail(*args,**kwargs):raise AssertionError('No search permitted')
    monkeypatch.setattr(wd,'_distribute_week',fail)
    d=validate_calendar_candidate(w,candidate,ctx,cfg,boundaries=known(w,ctx))
    assert d.comparison=='BETTER'


def test_determinism_and_no_input_mutation(sample):
    ctx,w,candidate,cfg=ranked(sample);before=(w.model_dump_json(),candidate.model_dump_json())
    a=validate_calendar_candidate(w,candidate,ctx,cfg,boundaries=known(w,ctx));b=validate_calendar_candidate(w,candidate,ctx,cfg,boundaries=known(w,ctx))
    assert a.model_dump_json()==b.model_dump_json() and before==(w.model_dump_json(),candidate.model_dump_json())


def test_existing_coordination_stream_unchanged_and_capture_cleanup(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0,2])
    with capture_calendar_coordination() as old:observe_generated_horizon((w,),ctx,cfg)
    with capture_calendar_coordination() as new:
        with capture_calendar_candidate_validation() as validation:observe_generated_horizon((w,),ctx,cfg)
    assert old==new and len(validation)==1
    assert not validation[0].candidate_calendar_ready_for_reconciliation_review
    with pytest.raises(RuntimeError):
        with capture_calendar_candidate_validation():raise RuntimeError('synthetic')
    with capture_calendar_candidate_validation() as later:observe_generated_horizon((w,),ctx,cfg)
    assert validation==later


@pytest.mark.parametrize('count',[1,2,3])
def test_exhaustive_admissible_candidates_are_validated_without_repair(sample,count):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY']*count,[0,2,4])
    from itertools import permutations
    for dates in permutations((w.week_start+timedelta(days=i) for i in (0,2,4)),count):
        candidate=w.model_copy(update={'sessions':tuple(shifted(s,d) for s,d in zip(w.sessions,dates))})
        d=validate_calendar_candidate(w,candidate,ctx,cfg,boundaries=known(w,ctx))
        assert not d.integrity_issues and not d.hard_conflicts and not d.not_evaluable
