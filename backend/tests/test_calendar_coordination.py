"""Synthetic scoped coordination and test-only exhaustive references."""
from datetime import timedelta
from itertools import product
from uuid import UUID
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.domains.planning import weekly_distribution as wd
from app.domains.planning.calendar_coordination import (
    BoundarySnapshot, boundary_pair, capture_calendar_coordination, coordinate_week,
    generated_boundaries, observe_generated_horizon, validate_candidate_identity,
    _SearchScope,
)
from app.domains.planning.session_compatibility import daily_capacity, explicit_doubles, pair_cost
from app.domains.planning.session_planning import SessionType
from tests.test_weekly_distribution import sample, fixture_week
from tests.test_compatible_double_sessions import pair_week
from tests.test_calendar_search_evolution import scored_assignments


def known(week,ctx):
    return tuple(b.model_copy(update={"coverage":"KNOWN_EMPTY"}) for b in boundary_pair(week,ctx))


@pytest.mark.parametrize('count',[0,1,2])
def test_fixed_partition_and_preservation(sample,count):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY']*3,[0,2,4])
    w=w.model_copy(update={'sessions':tuple(s.model_copy(update={'flexible':i>=count}) for i,s in enumerate(w.sessions))})
    result,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert len(d.fixed)==count and all(s in result.sessions for s in w.sessions[:count])
    assert sum(o.fixed_count for o in d.occupancy)==count
    validate_candidate_identity(w,result)


def test_known_fixed_occupancy_allows_compatible_shared_day_and_repair():
    ctx,w,cfg=pair_week(('swimming','strength'),'triathlon',('swim','bike','run'),days=(1,))
    fixed=w.sessions[1].model_copy(update={'flexible':False})
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'date':w.week_start}),fixed)})
    result,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert d.status=='VALID_IN_SCOPED_MODEL' and d.repair_accepted
    assert 'TRAINING_SLOT_UNAVAILABLE' in d.before_conflicts and not d.after_conflicts
    assert len({s.date for s in result.sessions})==1 and fixed in result.sessions
    day=next(o for o in d.occupancy if o.fixed_count)
    assert day.known_fixed_minutes==fixed.target_duration_minutes
    assert day.remaining_minutes==120-fixed.target_duration_minutes and day.remaining_sessions==1
    assert len(result.sessions)==2 and all('BRICK' not in s.session_type.value for s in result.sessions)


@pytest.mark.parametrize('kind',['minutes','slot','daily','unknown'])
def test_fixed_conflict_or_unknown_is_never_repaired_by_moving_fixed(sample,kind):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0])
    s=w.sessions[0].model_copy(update={'flexible':False,'target_duration_minutes':None if kind=='unknown' else 30})
    w=w.model_copy(update={'sessions':(s,)})
    slots=ctx.preferences.availability_slots
    if kind=='slot':slots=()
    if kind=='minutes':slots=(slots[0].model_copy(update={'available_minutes':20}),)
    if kind=='daily':slots=(slots[0].model_copy(update={'max_sessions':0}),)
    ctx=ctx.model_copy(update={'preferences':ctx.preferences.model_copy(update={'availability_slots':slots})})
    result,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert result==w and not d.repair_accepted and d.search is None
    assert d.status==('INDETERMINATE' if kind=='unknown' else 'FIXED_CONFLICT')
    if kind=='unknown':assert d.occupancy[0].remaining_minutes is None


def test_preference_does_not_make_session_fixed(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_LONG'],[0,4])
    ctx=ctx.model_copy(update={'preferences':ctx.preferences.model_copy(update={'preferred_long_run_day':4})})
    _,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert not d.fixed and d.search is not None


@pytest.mark.parametrize('side',[0,1])
def test_known_neighbor_long_requires_spacing_and_repairs(sample,side):
    ctx,w,cfg=fixture_week(sample,['RUN_LONG'],[0,2,4,6])
    b=list(known(w,ctx));date=w.week_start-timedelta(days=1) if side==0 else w.week_end+timedelta(days=1)
    b[side]=b[side].model_copy(update={'coverage':'KNOWN_SESSIONS','sessions':(w.sessions[0].model_copy(update={'date':date}),),'references':('neighbor',)})
    result,d=coordinate_week(w,ctx,cfg,boundaries=b)
    assert all(abs((s.date-date).days)>=cfg.minimum_same_long_spacing_days for s in result.sessions)
    assert not d.after_conflicts and d.repair_accepted


@pytest.mark.parametrize('coverage',['KNOWN_EMPTY','PARTIAL','UNKNOWN'])
def test_boundary_coverage_is_not_inferred_from_empty_rows(sample,coverage):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0,2])
    boundaries=tuple(b.model_copy(update={'coverage':coverage}) for b in known(w,ctx))
    _,d=coordinate_week(w,ctx,cfg,boundaries=boundaries)
    assert d.boundaries[0].coverage==coverage
    assert d.repair_accepted==(coverage=='KNOWN_EMPTY')
    assert ('ADJACENT_COVERAGE_INCOMPLETE' in d.not_evaluable)==(coverage!='KNOWN_EMPTY')


@pytest.mark.parametrize('bad',['athlete','context','range','identity','empty'])
def test_boundary_scope_validation(sample,bad):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0])
    b=known(w,ctx)[0]
    if bad=='athlete':b=b.model_copy(update={'athlete_id':UUID(int=99)})
    if bad=='context':b=b.model_copy(update={'context_fingerprint':'f'*64})
    if bad=='range':b=b.model_copy(update={'start':b.start-timedelta(days=7),'end':b.end-timedelta(days=7)})
    if bad in {'identity','empty'}:
        data=b.model_dump();data.update(sessions=(w.sessions[0].model_copy(update={'date':b.start}),),references=() if bad=='identity' else ('a',))
        with pytest.raises(ValidationError):BoundarySnapshot.model_validate(data)
    else:
        with pytest.raises(ValueError):coordinate_week(w,ctx,cfg,boundaries=(b,))


def test_duplicate_identity_and_no_import_of_completed_activities(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0]);boundaries=list(known(w,ctx))
    for i,b in enumerate(boundaries):boundaries[i]=b.model_copy(update={'coverage':'KNOWN_SESSIONS','sessions':(w.sessions[0].model_copy(update={'date':b.start}),),'references':('same-id',)})
    with pytest.raises(ValueError,match='DUPLICATE_BOUNDARY_IDENTITY'):coordinate_week(w,ctx,cfg,boundaries=boundaries)
    data=known(w,ctx)[0].model_dump();data['completed_activity_id']='activity-link'
    with pytest.raises(ValidationError):BoundarySnapshot.model_validate(data)


@pytest.mark.parametrize('sports,expected',[(('swimming','strength'),True),(('cycling','running'),True),(('swimming','cycling'),False)])
def test_fixed_pair_policy_reused(sports,expected):
    ctx,w,cfg=pair_week(sports,'triathlon',('swim','bike','run'))
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'flexible':False}),w.sessions[1])})
    _,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert d.repair_accepted==expected


def test_fixed_identity_and_content_mutations_are_rejected(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0]);w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'flexible':False}),)})
    for update in ({'date':w.week_start+timedelta(days=1)},{'target_duration_minutes':31}):
        bad=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update=update),)})
        with pytest.raises(ValueError):validate_candidate_identity(w,bad)


def test_limit_no_witness_distinct_from_checked_exhaustion(sample,monkeypatch):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY']*3,[0,2])
    monkeypatch.setattr(wd,'MAX_SEARCH_NODES',0)
    _,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert d.status=='LIMIT_NO_WITNESS' and d.search.limit_cutoffs and not d.repair_accepted
    assert d.global_feasibility=='NOT_EVALUATED' and d.optimality=='NOT_CLAIMED'


@pytest.mark.parametrize('fixed_count,count',[(0,2),(1,2),(1,3),(2,3)])
def test_exhaustive_oracle_with_fixed_occupancy_no_false_prunes(sample,fixed_count,count):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY']*count,[0,2,4])
    w=w.model_copy(update={'sessions':tuple(s.model_copy(update={'flexible':i>=fixed_count}) for i,s in enumerate(w.sessions))})
    fixed=w.sessions[:fixed_count];movable=w.sessions[fixed_count:];days=[w.week_start+timedelta(days=i) for i in (0,2,4)];expected=set()
    for vector in product(days,repeat=len(movable)):
        group_dates=[s.date for s in fixed]+list(vector)
        if all(group_dates.count(d)<=1 for d in set(group_dates)):expected.add(vector)
    actual,(_,report)=scored_assignments(lambda:coordinate_week(w,ctx,cfg,boundaries=known(w,ctx)))
    assert actual==expected and report.repair_accepted==bool(expected)


def test_generated_final_boundaries_distinguish_partial_and_known_empty(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0])
    empty=w.model_copy(update={'week_start':w.week_end+timedelta(days=1),'week_end':w.week_end+timedelta(days=7),'sessions':()})
    previous,next_=generated_boundaries(w,(w,empty),ctx)
    assert previous.coverage=='UNKNOWN' and next_.coverage=='KNOWN_EMPTY'
    truncated=empty.model_copy(update={'week_end':empty.week_end-timedelta(days=1)})
    assert generated_boundaries(w,(w,truncated),ctx)[1].coverage=='PARTIAL'


def test_horizon_capture_is_opt_in_deterministic_and_falls_back_on_unknown(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0,2]);before=w.model_dump_json()
    with capture_calendar_coordination() as first:observe_generated_horizon((w,),ctx,cfg)
    with capture_calendar_coordination() as second:observe_generated_horizon((w,),ctx,cfg)
    assert first==second and w.model_dump_json()==before
    assert not first[0].candidate_horizon_accepted and first[0].fallback
    with pytest.raises(ValueError):
        with capture_calendar_coordination():observe_generated_horizon((w,w),ctx,cfg)


def test_legacy_protected_output_and_nested_cleanup(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0,2]);off=wd.distribute_week(w,ctx,cfg)
    with capture_calendar_coordination() as outer:
        with pytest.raises(RuntimeError):
            with capture_calendar_coordination() as inner:observe_generated_horizon((w,),ctx,cfg);raise RuntimeError('synthetic')
        observe_generated_horizon((w,),ctx,cfg)
        on=wd.distribute_week(w,ctx,cfg)
    assert len(outer)==len(inner)==1 and on.model_dump_json()==off.model_dump_json()


@pytest.mark.parametrize('slot_missing',[True,False])
def test_competition_fixed_absent_slot_vs_zero_slot(sample,slot_missing):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0])
    event=w.sessions[0].model_copy(update={'discipline':'competition','session_type':SessionType.COMPETITION,'target_duration_minutes':None,'target_load':None,'load_floor':None,'load_ceiling':None,'flexible':False,'related_goal_ids':(ctx.goals[0].competition_goal_id,)})
    w=w.model_copy(update={'sessions':(event,)})
    slots=() if slot_missing else (ctx.preferences.availability_slots[0].model_copy(update={'available_minutes':0,'max_sessions':0}),)
    ctx=ctx.model_copy(update={'goals':(ctx.goals[0].model_copy(update={'event_date':event.date}),),'preferences':ctx.preferences.model_copy(update={'availability_slots':slots})})
    result,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert result==w and d.fixed[0].reason=='COMPETITION'
    assert d.repair_accepted==slot_missing
    assert d.occupancy[0].remaining_minutes==d.occupancy[0].remaining_sessions==0


def test_weekly_limit_is_input_conflict_not_deleted_sessions(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY']*2,[0,2])
    ctx=ctx.model_copy(update={'preferences':ctx.preferences.model_copy(update={'max_sessions_per_week':1})})
    result,d=coordinate_week(w,ctx,cfg,boundaries=known(w,ctx))
    assert result==w and d.status=='INPUT_CONFLICT' and 'WEEKLY_SESSION_LIMIT' in d.before_conflicts


@pytest.mark.parametrize('sports',[('swimming','strength'),('cycling','running'),('swimming','cycling')])
@pytest.mark.parametrize('minutes',[50,120])
def test_exhaustive_pair_and_fixed_minutes_oracle(sports,minutes):
    ctx,w,cfg=pair_week(sports,'triathlon',('swim','bike','run'),minutes=minutes,days=(1,3))
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'flexible':False}),w.sessions[1])})
    fixed,movable=w.sessions;days=[w.week_start+timedelta(days=i) for i in (1,3)];expected=set()
    for day in days:
        if day==fixed.date and (fixed.target_duration_minutes+movable.target_duration_minutes>minutes or pair_cost(fixed,movable,ctx) is None):continue
        expected.add((day,))
    actual,(_,d)=scored_assignments(lambda:coordinate_week(w,ctx,cfg,boundaries=known(w,ctx)))
    assert actual==expected and d.repair_accepted==bool(expected)


@pytest.mark.parametrize('coverage',['KNOWN_SESSIONS','PARTIAL'])
def test_exhaustive_long_neighbor_oracle_including_partial_evidence(sample,coverage):
    ctx,w,cfg=fixture_week(sample,['RUN_LONG'],[0,2,4,6]);bs=list(known(w,ctx));day=w.week_start-timedelta(days=1)
    bs[0]=bs[0].model_copy(update={'coverage':coverage,'sessions':(w.sessions[0].model_copy(update={'date':day}),),'references':('long-neighbor',)})
    expected={(w.week_start+timedelta(days=i),) for i in (0,2,4,6) if i+1>=cfg.minimum_same_long_spacing_days}
    actual,(_,d)=scored_assignments(lambda:coordinate_week(w,ctx,cfg,boundaries=bs))
    assert actual==expected
    assert d.repair_accepted==(coverage=='KNOWN_SESSIONS')


def test_fixed_key_spacing_is_soft_and_cost_reuses_existing_gap(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY','BIKE_LONG'],[0,1,3])
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'flexible':False,'key_session':True}),w.sessions[1].model_copy(update={'key_session':True}))})
    actual,(result,d)=scored_assignments(lambda:coordinate_week(w,ctx,cfg,boundaries=known(w,ctx)))
    assert (w.week_start+timedelta(days=1),) in actual
    assert d.repair_accepted and result.sessions[-1].date==w.week_start+timedelta(days=3)
    scope=_SearchScope(w,ctx,cfg,known(w,ctx));dates=(w.sessions[1].date,)
    base=(0,)*len(d.search.score_terms)+(dates,)
    with patch.object(scope,'_anchor_cost',wraps=scope._anchor_cost) as cost:
        a=scope.additional_score(base,w.sessions[1:],dates,range(7))
        b=scope.additional_score(base,w.sessions[1:],dates,range(7))
        assert a==b and cost.call_count==1
    assert _SearchScope(w,ctx,cfg,known(w,ctx))._anchor_costs=={}


def test_final_horizon_validation_retains_known_cross_boundary_conflicts(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_LONG'],[0,6])
    left=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'date':w.week_end}),)})
    right=w.model_copy(update={'week_start':w.week_start+timedelta(days=7),'week_end':w.week_end+timedelta(days=7),'sessions':(w.sessions[0].model_copy(update={'date':w.week_end+timedelta(days=1)}),)})
    with capture_calendar_coordination() as reports:observe_generated_horizon((left,right),ctx,cfg)
    assert any('SAME_LONG_SPACING' in x for x in reports[0].final_conflicts)
    assert reports[0].repair_passes==1 and not reports[0].candidate_horizon_accepted


def test_foreign_goal_identity_rejected_without_database_access(sample):
    ctx,w,cfg=fixture_week(sample,['RUN_EASY'],[0])
    w=w.model_copy(update={'sessions':(w.sessions[0].model_copy(update={'related_goal_ids':(UUID(int=999),)}),)})
    with pytest.raises(ValueError,match='SESSION_GOAL_OUTSIDE_PLANNING_CONTEXT'):coordinate_week(w,ctx,cfg)
