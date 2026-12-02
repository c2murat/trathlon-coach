"""Synthetic search observations; no new scheduling policy or athlete data."""
from contextlib import contextmanager
from types import SimpleNamespace
from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.domains.planning import weekly_distribution as wd
from app.domains.planning.calendar_search_diagnostics import capture_calendar_search, current_observer
from tests.test_weekly_distribution import sample, fixture_week
from tests.test_compatible_double_sessions import pair_week


def observe(week, ctx, config, **kwargs):
    before = week.model_dump_json()
    off = wd.distribute_week(week, ctx, config, **kwargs)
    values = []
    on = wd.distribute_week(week, ctx, config, diagnostics_observer=values.append, **kwargs)
    assert on.model_dump_json() == off.model_dump_json()
    assert week.model_dump_json() == before
    assert len(values) == 1
    d = values[0]
    assert d.global_feasibility == "NOT_EVALUATED"
    assert d.domain_probes == sum(d.domain_sizes) + sum(c.count for c in d.domain_rejections)
    assert d.branch_attempts == d.branch_assignments + sum(c.count for c in d.branch_rejections)
    return on, d


@pytest.mark.parametrize("types,days", [(["RUN_EASY"], [0]), (["GENERAL_STRENGTH"]*2,[0,2,4]), (["RUN_LONG","BIKE_LONG"],[0,2,4])])
def test_witnesses_counts_score_and_identity(sample, types, days):
    ctx, week, config = fixture_week(sample, types, days)
    _, d = observe(week,ctx,config)
    assert d.outcome == "WITNESS_IN_CHECKED_MODEL"
    assert d.assigned_movable_in_witness == len(types)
    assert d.states_visited + d.limit_cutoffs == d.branch_assignments + 1
    assert d.complete_assignments_evaluated > 0
    assert d.score_terms and len(d.tie_break_dates) == len(types)


def test_exhausted_without_witness_is_only_a_statement_about_checked_model(sample):
    ctx, week, config = fixture_week(sample,["RUN_EASY"]*2,[0])
    _,d=observe(week,ctx,config)
    assert d.outcome=="NO_WITNESS_IN_CHECKED_MODEL"
    assert d.termination=="EXHAUSTED_CHECKED_MODEL" and d.limit_cutoffs==0
    assert d.complete_assignments_evaluated==0 and d.assigned_movable_in_witness is None
    assert any(c.reason=="DAILY_SESSION_LIMIT" for c in d.branch_rejections)
    assert d.score_terms==() and d.global_feasibility=="NOT_EVALUATED"


@pytest.mark.parametrize("valid_seed",[True,False])
def test_incomplete_search_keeps_seed_and_never_claims_infeasibility(sample,monkeypatch,valid_seed):
    ctx, week, config=fixture_week(sample,["RUN_EASY"]*2,[0,1] if valid_seed else [0])
    monkeypatch.setattr(wd,"MAX_SEARCH_NODES",1)
    _,d=observe(week,ctx,config)
    assert d.states_visited==1 and d.limit_cutoffs>0 and d.termination=="NODE_LIMIT"
    assert d.initial_seed_valid_in_model==valid_seed
    assert d.outcome==("WITNESS_IN_CHECKED_MODEL" if valid_seed else "NO_WITNESS_IN_CHECKED_MODEL")
    assert d.optimality=="NOT_PROVEN"


def test_exact_node_threshold_can_still_be_exhaustive(sample,monkeypatch):
    ctx, week, config=fixture_week(sample,["RUN_EASY"],[0])
    monkeypatch.setattr(wd,"MAX_SEARCH_NODES",2)
    _,d=observe(week,ctx,config)
    assert d.node_threshold_reached and d.limit_cutoffs==0
    assert d.termination=="EXHAUSTED_CHECKED_MODEL" and d.optimality=="WITHIN_CHECKED_MODEL"


@pytest.mark.parametrize("minutes,daily,reason",[(50,2,"DAILY_MINUTES"),(120,1,"DAILY_SESSION_LIMIT")])
def test_daily_rejections_are_disjoint_observed_events(minutes,daily,reason):
    ctx,week,config=pair_week(("swimming","strength"),"triathlon",("swim","bike","run"),minutes=minutes,daily=daily)
    _,d=observe(week,ctx,config)
    assert d.outcome=="NO_WITNESS_IN_CHECKED_MODEL"
    assert any(c.reason==reason for c in d.branch_rejections)


@pytest.mark.parametrize("sports,category,legs,expected",[
    (("swimming","strength"),"triathlon",("swim","bike","run"),True),
    (("cycling","running"),"duathlon",("bike","run"),True),
    (("cycling","running"),"triathlon",("swim","bike","run"),True),
    (("swimming","cycling"),"triathlon",("swim","bike","run"),False),
])
def test_pair_observation_never_creates_a_brick(sports,category,legs,expected):
    ctx,week,config=pair_week(sports,category,legs)
    result,d=observe(week,ctx,config)
    assert d.pair_policy_applied
    assert (d.outcome=="WITNESS_IN_CHECKED_MODEL")==expected
    assert len(result.sessions)==2 and all("BRICK" not in s.session_type.value for s in result.sessions)
    if not expected:assert any(c.reason=="PAIR_INCOMPATIBLE" for c in d.branch_rejections)


def test_fixed_only_preserves_legacy_callback_without_certifying_input(sample):
    ctx,week,config=fixture_week(sample,["RUN_EASY"],[0])
    week=week.model_copy(update={"sessions":tuple(s.model_copy(update={"flexible":False,"target_duration_minutes":None}) for s in week.sessions)})
    status=[];result,d=observe(week,ctx,config,status_observer=status.append)
    assert status==[True,True] and result==week
    assert d.fixed_sessions==1 and d.states_visited==0
    assert d.termination=="NO_MOVABLE_SESSIONS" and d.outcome=="NOT_EVALUATED"
    assert d.initial_seed_valid_in_model is None
    assert "DURATION_UNKNOWN_LEGACY_ZERO_ARITHMETIC_NOT_CERTIFIED" in d.limitations


def test_fixed_day_effect_and_unknown_neighbor_context(sample):
    ctx,week,config=fixture_week(sample,["RUN_EASY"]*2,[0,1])
    fixed=week.sessions[0].model_copy(update={"flexible":False})
    week=week.model_copy(update={"sessions":(fixed,week.sessions[1])})
    result,d=observe(week,ctx,config)
    assert fixed in result.sessions and d.fixed_sessions==1
    assert any(c.reason=="FIXED_SESSION_DATE" for c in d.domain_rejections)
    assert d.boundary_context=="UNDECLARED" and d.supplied_neighbor_sessions==0
    assert "ADJACENT_CALENDAR_COVERAGE_UNDECLARED" in d.limitations


@pytest.mark.parametrize("kind,reason",[("event","EVENT_DATE"),("strength","EXISTING_PRE_EVENT_STRENGTH_RULE"),("duration","INDIVIDUAL_DURATION_EXCEEDS_SLOT"),("neighbor","EXISTING_NEIGHBOR_LONG_SPACING")])
def test_domain_discard_reasons_are_first_failures_not_global_causes(sample,kind,reason):
    ctx,week,config=fixture_week(sample,["GENERAL_STRENGTH" if kind=="strength" else "RUN_LONG"],[1])
    others=()
    if kind in {"event","strength"}:
        ctx=ctx.model_copy(update={"goals":(ctx.goals[0].model_copy(update={"event_date":week.week_start+timedelta(days=3 if kind=="strength" else 1)}),)})
    if kind=="duration":week=week.model_copy(update={"sessions":(week.sessions[0].model_copy(update={"target_duration_minutes":700}),)})
    if kind=="neighbor":others=(week.sessions[0].model_copy(update={"date":week.week_start-timedelta(days=1)}),)
    _,d=observe(week,ctx,config,other_sessions=others)
    assert any(c.reason==reason for c in d.domain_rejections)
    assert d.global_feasibility=="NOT_EVALUATED"


def test_no_additional_consumption_of_unknown_neighbor_iterable(sample):
    ctx,week,config=fixture_week(sample,["RUN_LONG"],[1])
    source=week.sessions[0].model_copy(update={"date":week.week_start-timedelta(days=1)})
    off=wd.distribute_week(week,ctx,config,iter((source,)))
    records=[];on=wd.distribute_week(week,ctx,config,iter((source,)),diagnostics_observer=records.append)
    assert on.model_dump_json()==off.model_dump_json()
    assert records[0].supplied_neighbor_sessions is None


def test_nested_capture_and_exception_do_not_leak_state(sample):
    ctx,week,config=fixture_week(sample,["RUN_EASY"],[0,1])
    assert current_observer() is None
    with capture_calendar_search() as outer:
        with pytest.raises(RuntimeError):
            with capture_calendar_search(boundary_context="GENERATED_CALENDAR_SNAPSHOT") as inner:
                wd.distribute_week(week,ctx,config);raise RuntimeError("synthetic")
        wd.distribute_week(week,ctx,config)
    assert len(inner)==len(outer)==1 and current_observer() is None
    assert inner[0].boundary_context=="GENERATED_CALENDAR_SNAPSHOT"
    assert outer[0].boundary_context=="UNDECLARED"


@pytest.mark.parametrize("kind",["duration","range"])
def test_insufficient_or_invalid_input_is_not_promoted_to_certification(sample,kind):
    ctx,week,config=fixture_week(sample,["RUN_EASY"],[0])
    if kind=="duration":
        week=week.model_copy(update={"sessions":(week.sessions[0].model_copy(update={"target_duration_minutes":None}),)})
    else:week=week.model_copy(update={"week_end":week.week_start-timedelta(days=1)})
    _,d=observe(week,ctx,config)
    assert d.input_quality==("INSUFFICIENT" if kind=="duration" else "INVALID")
    assert d.optimality!="WITHIN_CHECKED_MODEL"
    assert d.global_feasibility=="NOT_EVALUATED"


def test_concurrent_captures_are_request_local(sample):
    import asyncio
    ctx,week,config=fixture_week(sample,["RUN_EASY"],[0])
    async def task(delta):
        other=week.model_copy(update={"week_start":week.week_start+timedelta(days=delta),"week_end":week.week_end+timedelta(days=delta),
            "sessions":tuple(s.model_copy(update={"date":s.date+timedelta(days=delta)}) for s in week.sessions)})
        with capture_calendar_search() as records:
            await asyncio.sleep(0)
            wd.distribute_week(other,ctx,config)
        return records
    async def run():return await asyncio.gather(task(0),task(7))
    a,b=asyncio.run(run())
    assert len(a)==len(b)==1 and a[0].week_start!=b[0].week_start
    assert current_observer() is None


def test_frozen_contract_determinism_and_counter_validation(sample):
    ctx,week,config=fixture_week(sample,["RUN_EASY"]*2,[0,1,2])
    _,a=observe(week,ctx,config);_,b=observe(week,ctx,config)
    assert a.model_dump_json()==b.model_dump_json()
    with pytest.raises(ValidationError):a.states_visited=0
    for update in ({"branch_attempts":-1},{"domain_probes":a.domain_probes+1}):
        with pytest.raises(ValidationError):type(a).model_validate(a.model_dump()|update)
    assert not any(k in a.model_dump() for k in ("timestamp","elapsed_ms","run_id"))


def to_need(s):
    return SimpleNamespace(discipline=s.discipline,session_type=s.session_type,purpose=s.purpose,intensity=s.intensity,
        priority=s.priority,key=s.key_session,optional=s.optional,duration=s.target_duration_minutes,load=s.target_load,
        share=s.discipline_target_share,goals=s.related_goal_ids,phase=s.phase)


@pytest.mark.parametrize("mode",["success","fallback","weekly_limit"])
def test_structural_attempts_and_unplaced_are_not_conflated(sample,mode):
    ctx,week,config=fixture_week(sample,["RUN_EASY"]*2,[0,1] if mode=="success" else [0])
    needs=[to_need(s) for s in week.sessions]
    partial=week.model_copy(update={"sessions":week.sessions[:1]})
    budget=SimpleNamespace(max_sessions=1 if mode=="weekly_limit" else 2,iso_year=week.iso_year,iso_week=week.iso_week,week_start=week.week_start,week_end=week.week_end)
    before={1:"NO_FEASIBLE_DAY_FOR_DURATION_COMPATIBILITY_AND_AVAILABILITY"};after=dict(before)
    off=wd.distribute_structural_week(partial,ctx,config,(),budget,needs,before)
    with capture_calendar_search() as records:on=wd.distribute_structural_week(partial,ctx,config,(),budget,needs,after)
    assert on.model_dump_json()==off.model_dump_json() and before==after
    assert len(records)==(2 if mode=="fallback" else 1)
    assert all(d.intended_training_sessions==2 and d.input_unplaced_sessions==1 for d in records)
    if mode=="success":assert not after and records[0].attempt=="complete_intent"
    if mode=="fallback":assert [d.attempt for d in records]==["complete_intent","retained_week"]
    if mode=="weekly_limit":assert records[0].notes==("FULL_ATTEMPT_NOT_RUN_WEEKLY_LIMIT",)


@pytest.mark.parametrize("target",[None,6])
def test_application_report_is_ephemeral_and_matches_off_artifact(monkeypatch,target):
    from sqlalchemy.orm import Session
    import app.application.planning_preview as application
    from app.domains.planning.execution_adaptation import build_execution_adaptation_context
    from app.domains.planning.execution_proposals import build_execution_adaptation_proposal_context
    from tests.test_execution_adaptation import context as evidence_context
    from tests.test_weekly_intent_shadow import profile_context
    from tests.test_planning_preview_application import seeded
    ctx=profile_context();ctx=ctx.model_copy(update={"preferences":ctx.preferences.model_copy(update={"target_sessions_per_week":target})})
    evidence=evidence_context().model_copy(update={"athlete_profile_id":ctx.request.athlete_id,"as_of_date":ctx.request.planning_date})
    proposals=build_execution_adaptation_proposal_context(build_execution_adaptation_context(evidence))
    monkeypatch.setattr(application.PlanningContextAssembler,"assemble",lambda *a,**k:ctx)
    monkeypatch.setattr(application.ExecutionAdaptationProposalAssembler,"assemble",lambda *a,**k:proposals)
    engine,_,_,user,_=seeded()
    with Session(engine) as db:
        app=application.PlanningPreviewApplication(db);on=app.generate(request=ctx.request,user_id=user)
        report=app.calendar_search_report
        assert report.attempts and report.context_fingerprint==ctx.fingerprint
        assert "calendar_search_report" not in on.artifact
        @contextmanager
        def disabled(**kwargs):yield []
        monkeypatch.setattr(application,"capture_calendar_search",disabled)
        off=app.generate(request=ctx.request,user_id=user)
        assert off.artifact==on.artifact and off.artifact_fingerprint==on.artifact_fingerprint
        monkeypatch.setattr(application.PlanningContextAssembler,"assemble",lambda *a,**k:(_ for _ in ()).throw(ValueError("synthetic")))
        with pytest.raises(ValueError):app.generate(request=ctx.request,user_id=user)
        assert app.calendar_search_report is None and current_observer() is None
