"""Exhaustive small oracles are test-only, never a production scheduler."""
from collections import Counter
from itertools import product
import sys

import pytest

from app.domains.planning import weekly_distribution as wd
from app.domains.planning.calendar_search_diagnostics import capture_calendar_search_evolution, capture_calendar_search
from app.domains.planning.session_compatibility import daily_capacity, explicit_doubles, pair_cost
from tests.test_weekly_distribution import sample, fixture_week
from tests.test_compatible_double_sessions import pair_week


def evolved(week, ctx, cfg):
    metrics={"seeds":[],"unique":0,"probes":0,"prunes":Counter()}; diagnostics=[]
    result=wd._distribute_week(week,ctx,cfg,diagnostics_observer=diagnostics.append,_evolution=metrics)
    return result,diagnostics[0],metrics


def oracle(week,ctx,cfg):
    # Fixtures have no fixed/events/neighbors in range. Test an independent
    # finite product, including daily group constraints, never greedy/search.
    slots={s.weekday:s for s in ctx.preferences.availability_slots}
    days=[week.week_start+wd.timedelta(days=i) for i in range(7) if i in slots]
    valid=set()
    for dates in product(days,repeat=len(week.sessions)):
        okay=True
        for day in set(dates):
            group=[s for s,d in zip(week.sessions,dates) if d==day];slot=slots[day.weekday()]
            if len(group)>daily_capacity(ctx,slot,cfg) or sum(s.target_duration_minutes or 0 for s in group)>slot.available_minutes:okay=False
            if explicit_doubles(ctx) and any(pair_cost(s,t,ctx) is None for i,s in enumerate(group) for t in group[:i]):okay=False
        if okay:valid.add(dates)
    return valid


def scored_assignments(call):
    values=set();previous=sys.getprofile()
    def collect(frame,event,arg):
        if event=="call" and frame.f_code.co_name=="score" and frame.f_code.co_filename==wd.__file__:
            values.add(tuple(frame.f_locals["dates"]))
    sys.setprofile(collect)
    try:result=call()
    finally:sys.setprofile(previous)
    return values,result


@pytest.mark.parametrize("count,days,doubles",[(1,[0],False),(2,[0],False),(2,[0,2],False),(3,[0,2],False),(3,[0,2,4],False),(3,[0,2],True),(4,[0,2],True)])
def test_safe_prunes_preserve_entire_admissible_set(sample,count,days,doubles):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"]*count,days,doubles)
    expected=oracle(week,ctx,cfg)
    old,_=scored_assignments(lambda:wd.distribute_week(week,ctx,cfg))
    new,(_,diag,m)=scored_assignments(lambda:evolved(week,ctx,cfg))
    assert old==new==expected
    assert (diag.outcome=="WITNESS_IN_CHECKED_MODEL")==bool(expected)
    assert diag.limit_cutoffs==0


@pytest.mark.parametrize("sports,category,legs",[(('swimming','strength'),'triathlon',('swim','bike','run')),(('cycling','running'),'duathlon',('bike','run')),(('swimming','cycling'),'triathlon',('swim','bike','run'))])
def test_pair_oracles_keep_distinct_sessions_no_brick(sports,category,legs):
    ctx,week,cfg=pair_week(sports,category,legs,days=(1,3))
    values,(result,d,m)=scored_assignments(lambda:evolved(week,ctx,cfg))
    assert values==oracle(week,ctx,cfg)
    assert len(result.sessions)==2 and all('BRICK' not in s.session_type.value for s in result.sessions)


def test_seed_identity_trace_and_determinism(sample):
    ctx,week,cfg=fixture_week(sample,["RUN_LONG","GENERAL_STRENGTH","RUN_EASY"],[0,2,4])
    a,da,ma=evolved(week,ctx,cfg);b,db,mb=evolved(week,ctx,cfg)
    assert a==b and da==db and ma==mb
    assert [s.strategy for s in ma['seeds']]==['original','restricted_preferred','reverse_restricted','compatible_double']
    unique=[s.dates for s in ma['seeds'] if s.valid_in_model and s.duplicate_of is None]
    assert len(set(unique))==ma['unique']
    assert ma['seeds'][0].valid_in_model
    assert da.tie_break_dates <= tuple(s.date for s in week.sessions) or da.score_terms


def test_exact_duplicate_seed_is_not_evaluated_twice(sample):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"],[0])
    _,d,m=evolved(week,ctx,cfg)
    assert m['unique']==1 and all(s.duplicate_of==0 for s in m['seeds'][1:])


@pytest.mark.parametrize("kind",['count','minutes','empty'])
def test_proven_residual_prunes(sample,kind):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"]*(3 if kind=='count' else 2),[0] if kind=='empty' else [0,2],doubles=kind=='minutes')
    if kind=='minutes':
        prefs=ctx.preferences.model_copy(update={'availability_slots':tuple(s.model_copy(update={'available_minutes':40}) for s in ctx.preferences.availability_slots)})
        ctx=ctx.model_copy(update={'preferences':prefs})
        week=week.model_copy(update={'sessions':tuple(s.model_copy(update={'target_duration_minutes':45}) for s in week.sessions)})
    _,d,m=evolved(week,ctx,cfg)
    assert sum(m['prunes'].values())>0 and d.complete_assignments_evaluated==0
    assert d.global_feasibility=='NOT_EVALUATED'


def test_aggregate_minutes_bound_and_unknown_not_used_as_proof(sample):
    ctx,week,cfg=fixture_week(sample,['RUN_EASY']*3,[0,2],doubles=True)
    ctx=ctx.model_copy(update={'preferences':ctx.preferences.model_copy(update={'availability_slots':tuple(s.model_copy(update={'available_minutes':40}) for s in ctx.preferences.availability_slots)})})
    _,_,m=evolved(week,ctx,cfg)
    assert m['prunes']['INSUFFICIENT_RESIDUAL_MINUTES']==1
    unknown=week.model_copy(update={'sessions':tuple(s.model_copy(update={'target_duration_minutes':None}) for s in week.sessions)})
    _,d,m=evolved(unknown,ctx,cfg)
    assert not m['prunes']['INSUFFICIENT_RESIDUAL_MINUTES'] and d.input_quality=='INSUFFICIENT'


def test_soft_preferred_rest_miss_keeps_feasible_leaves(sample):
    ctx,week,cfg=fixture_week(sample,['RUN_EASY'],[0])
    ctx=ctx.model_copy(update={'preferences':ctx.preferences.model_copy(update={'preferred_rest_days':(0,)})})
    values,(_,d,m)=scored_assignments(lambda:evolved(week,ctx,cfg))
    assert values==oracle(week,ctx,cfg) and values
    assert not m['prunes']


@pytest.mark.parametrize('limit',[1,2,3])
def test_limit_is_incomplete_not_global_impossibility(sample,monkeypatch,limit):
    ctx,week,cfg=fixture_week(sample,['RUN_EASY']*2,[0,2,4])
    monkeypatch.setattr(wd,'MAX_SEARCH_NODES',limit)
    _,d,m=evolved(week,ctx,cfg)
    assert d.states_visited<=limit and d.limit_cutoffs>0
    assert d.termination=='NODE_LIMIT' and d.optimality=='NOT_PROVEN' and d.global_feasibility=='NOT_EVALUATED'
    assert d.states_visited+d.limit_cutoffs==d.branch_assignments+1


def test_internal_capture_preserves_effective_calendar_and_original_diagnostics(sample):
    ctx,week,cfg=fixture_week(sample,['GENERAL_STRENGTH']*2,[0,2,4])
    with capture_calendar_search() as old:off=wd.distribute_week(week,ctx,cfg)
    with capture_calendar_search_evolution() as comparisons:
        with capture_calendar_search() as new:on=wd.distribute_week(week,ctx,cfg)
    assert off.model_dump_json()==on.model_dump_json() and old==new
    assert len(comparisons)==1 and comparisons[0].baseline==old[0]
    assert comparisons[0].heuristic_discards==comparisons[0].score_prunes==0


def test_no_state_dominance_or_role_collapsing(sample):
    ctx,week,cfg=fixture_week(sample,['RUN_EASY']*3,[0,2,4])
    values,(_,d,m)=scored_assignments(lambda:evolved(week,ctx,cfg))
    assert len(values)==6 and values==oracle(week,ctx,cfg)
    assert all(len(s.dates)==3 for s in m['seeds'] if s.complete)


def test_capture_nested_exception_restores_and_no_extra_iterator_reads(sample):
    ctx,week,cfg=fixture_week(sample,['RUN_EASY'],[0])
    with capture_calendar_search_evolution() as outer:
        with pytest.raises(RuntimeError):
            with capture_calendar_search_evolution() as inner:
                wd.distribute_week(week,ctx,cfg);raise RuntimeError('synthetic')
        wd.distribute_week(week,ctx,cfg,other_sessions=iter(()))
    assert len(inner)==len(outer)==1 and outer[0].candidate is None
    assert outer[0].note=='NEIGHBOR_ITERABLE_NOT_REPLAYABLE'


def test_fixed_and_legacy_strength_are_unchanged(sample):
    ctx,week,cfg=fixture_week(sample,['GENERAL_STRENGTH','RUN_EASY'],[0,2,4])
    week=week.model_copy(update={'sessions':(week.sessions[0].model_copy(update={'flexible':False,'target_duration_minutes':24}),week.sessions[1])})
    with capture_calendar_search_evolution() as rows:result=wd.distribute_week(week,ctx,cfg)
    assert week.sessions[0] in result.sessions
    assert rows[0].candidate.constraint_context.fixed_indices==(0,)
    assert rows[0].candidate.constraint_context.neighbor_coverage=='UNKNOWN'


@pytest.mark.parametrize('sport',['cycling','swimming'])
def test_single_sport_oracles(sport):
    sports=(sport,'strength')
    ctx,week,cfg=pair_week(sports,'triathlon',('swim','bike','run'),days=(1,3))
    week=week.model_copy(update={'sessions':week.sessions[:1]})
    values,(_,d,m)=scored_assignments(lambda:evolved(week,ctx,cfg))
    assert values==oracle(week,ctx,cfg) and values


def test_complete_seed_recovers_witness_at_same_small_dfs_budget(sample,monkeypatch):
    ctx,week,cfg=fixture_week(sample,['RUN_EASY']*2,[0,2])
    week=week.model_copy(update={'sessions':tuple(s.model_copy(update={'date':week.week_start}) for s in week.sessions)})
    monkeypatch.setattr(wd,'MAX_SEARCH_NODES',1)
    with capture_calendar_search_evolution() as rows:wd.distribute_week(week,ctx,cfg)
    row=rows[0]
    assert row.baseline.outcome=='NO_WITNESS_IN_CHECKED_MODEL'
    assert row.candidate.outcome=='WITNESS_IN_CHECKED_MODEL' and row.quality=='NEW_WITNESS'
    assert row.candidate.states_visited==row.baseline.states_visited==1
    assert not row.seeds[0].valid_in_model and row.unique_valid_seeds>=1
