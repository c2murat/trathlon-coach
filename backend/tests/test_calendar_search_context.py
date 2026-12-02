"""Synthetic context evidence; no fixed/neighbor coordinator or new policy."""
from datetime import timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.domains.planning.calendar_search_context import build_calendar_constraint_context, score_term_names
from app.domains.planning import weekly_distribution as wd
from app.domains.planning.session_planning import SessionType
from tests.test_weekly_distribution import sample, fixture_week
from tests.test_compatible_double_sessions import pair_week


def rules(value):
    return {r.rule: r for r in value.rules}


@pytest.mark.parametrize("fixed_count", [0, 1, 2])
def test_input_partition_and_existing_fixed_policy(sample, fixed_count):
    ctx, week, cfg = fixture_week(sample, ["RUN_EASY"]*3, [0, 2, 4])
    week = week.model_copy(update={"sessions": tuple(s.model_copy(update={"flexible": i >= fixed_count}) for i,s in enumerate(week.sessions))})
    c = build_calendar_constraint_context(week, ctx, cfg)
    assert c.fixed_indices == tuple(range(fixed_count))
    assert c.movable_indices == tuple(range(fixed_count, 3))
    assert sum(d.known_duration_minutes for d in c.days) == 90
    assert sum(len(d.session_indices) for d in c.days) == 3
    assert sum(d.blocked_by_existing_fixed_policy for d in c.days) == fixed_count
    assert c.days[0].fixed_indices == ((0,) if fixed_count else ())


@pytest.mark.parametrize("minutes,reason", [(20, "INPUT_KNOWN_MINUTES_EXCEED_SLOT"), (None, "INPUT_HAS_NO_TRAINING_SLOT_EVENT_POLICY_NOT_CERTIFIED")])
def test_fixed_input_conflict_is_observed_without_repair(sample, minutes, reason):
    ctx, week, cfg = fixture_week(sample, ["RUN_EASY"], [0])
    week = week.model_copy(update={"sessions": (week.sessions[0].model_copy(update={"flexible": False}),)})
    slots = () if minutes is None else (ctx.preferences.availability_slots[0].model_copy(update={"available_minutes": minutes}),)
    ctx = ctx.model_copy(update={"preferences": ctx.preferences.model_copy(update={"availability_slots": slots})})
    before = week.model_dump_json(); records=[]
    assert wd.distribute_week(week, ctx, cfg, diagnostics_observer=records.append).model_dump_json() == before
    d = records[0]
    assert reason in d.constraint_context.days[0].observations
    assert d.outcome == "NOT_EVALUATED" and d.global_feasibility == "NOT_EVALUATED"
    assert rules(d.constraint_context)["fixed_content_validation"].status == "NOT_EVALUABLE"


@pytest.mark.parametrize("unknown", [False, True])
def test_duration_unknown_is_not_zero_and_is_not_legacy_inferred(sample, unknown):
    ctx, week, cfg = fixture_week(sample, ["RUN_EASY"]*2, [0], doubles=True)
    week = week.model_copy(update={"sessions": (week.sessions[0], week.sessions[1].model_copy(update={"target_duration_minutes": None if unknown else 24}))})
    c=build_calendar_constraint_context(week, ctx, cfg); day=c.days[0]
    assert day.known_duration_minutes == (30 if unknown else 54)
    assert day.unknown_duration_sessions == int(unknown)
    assert day.duration_complete_for_input is not unknown
    assert rules(c)["daily_minutes"].status == ("NOT_EVALUABLE" if unknown else "SUPPORTED_BY_SEARCH")
    other=cfg.model_copy(update={"default_strength_minutes": 24})
    assert c == build_calendar_constraint_context(week, ctx, other)


def test_preferred_long_is_not_fixed_and_priority_is_not_new_weight(sample):
    ctx, week, cfg=fixture_week(sample, ["RUN_LONG"], [0, 2])
    ctx=ctx.model_copy(update={"preferences": ctx.preferences.model_copy(update={"preferred_long_run_day":2})})
    c=build_calendar_constraint_context(week, ctx, cfg)
    assert c.movable_indices==(0,) and not c.fixed_indices
    assert rules(c)["long_day_misses"].kind=="SOFT"
    assert rules(c)["session_priority"].kind=="CONTEXT"
    assert rules(c)["daily_session_limit"].kind=="HARD"


def test_competition_is_fixed_even_if_flag_is_flexible_and_duration_is_unknown(sample):
    ctx, week, cfg=fixture_week(sample, ["RUN_EASY"], [0])
    event=week.sessions[0].model_copy(update={"session_type":SessionType.COMPETITION,"discipline":"competition","target_duration_minutes":None,"flexible":True})
    week=week.model_copy(update={"sessions":(event,)})
    c=build_calendar_constraint_context(week,ctx,cfg)
    assert c.fixed_indices==(0,) and not c.movable_indices
    assert c.days[0].known_duration_minutes==0 and not c.days[0].duration_complete_for_input
    assert c.days[0].unknown_duration_sessions==1


@pytest.mark.parametrize("sports,category,legs,valid", [
    (("swimming","strength"),"triathlon",("swim","bike","run"),True),
    (("cycling","running"),"duathlon",("bike","run"),True),
    (("swimming","cycling"),"triathlon",("swim","bike","run"),False),
])
def test_pair_policy_reuses_actual_search_no_brick_and_single_count(sports,category,legs,valid):
    ctx,week,cfg=pair_week(sports,category,legs)
    records=[]; original=week.model_dump_json()
    result=wd.distribute_week(week,ctx,cfg,diagnostics_observer=records.append)
    d=records[0]; c=d.constraint_context
    assert rules(c)["pair_compatibility"].status=="SUPPORTED_BY_SEARCH"
    assert (d.outcome=="WITNESS_IN_CHECKED_MODEL")==valid
    assert sum(len(day.session_indices) for day in c.days)==2
    assert sum(day.known_duration_minutes for day in c.days)==sum(s.target_duration_minutes for s in week.sessions)
    assert len(result.sessions)==2 and all("BRICK" not in s.session_type.value for s in result.sessions)
    assert rules(c)["explicit_brick"].status=="NOT_EVALUABLE" and week.model_dump_json()==original


def test_daily_limit_conflict_and_unknown_activity_link_scope():
    ctx,week,cfg=pair_week(("swimming","strength"),"triathlon",("swim","bike","run"),daily=1)
    c=build_calendar_constraint_context(week,ctx,cfg)
    assert any("INPUT_SESSION_COUNT_EXCEEDS_TRAINING_CAPACITY" in day.observations for day in c.days)
    assert rules(c)["planned_activity_link_identity"].status=="NOT_EVALUABLE"
    assert rules(c)["weekly_capacity"].status=="UPSTREAM_ONLY"


@pytest.mark.parametrize("generated", [False, True])
def test_boundary_scope_never_certifies_known_empty_calendar(sample,generated):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"],[0])
    c=build_calendar_constraint_context(week,ctx,cfg,generated_snapshot=generated)
    assert c.neighbor_coverage==("PARTIAL_GENERATED_SNAPSHOT" if generated else "UNKNOWN")
    assert rules(c)["adjacent_calendar_completeness"].status=="NOT_EVALUABLE"
    # Known-with-sessions / known-empty require the future 6.4 coverage contract.
    with pytest.raises(ValidationError):
        type(c).model_validate({**c.model_dump(),"neighbor_coverage":"KNOWN_EMPTY"})


def test_outside_week_references_and_no_hidden_occupancy(sample):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"],[0])
    week=week.model_copy(update={"sessions":(week.sessions[0].model_copy(update={"date":week.week_start-timedelta(days=1)}),)})
    c=build_calendar_constraint_context(week,ctx,cfg)
    assert c.outside_week_indices==(0,) and sum(len(d.session_indices) for d in c.days)==0


@pytest.mark.parametrize("mutation", ["partition", "duplicate", "unknown"])
def test_invalid_context_contract_rejected(sample,mutation):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"],[0])
    c=build_calendar_constraint_context(week,ctx,cfg); data=c.model_dump()
    if mutation=="partition": data["fixed_indices"]=(0,)
    elif mutation=="duplicate": data["days"][0]["session_indices"]=(0,0)
    else: data["days"][0]["duration_complete_for_input"]=False
    with pytest.raises(ValidationError): type(c).model_validate(data)


def test_athlete_isolation_determinism_and_input_binding(sample):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"],[0])
    before=week.model_dump_json(); a=build_calendar_constraint_context(week,ctx,cfg)
    other=ctx.model_copy(update={"request":ctx.request.model_copy(update={"athlete_id":UUID(int=123)})})
    b=build_calendar_constraint_context(week,other,cfg)
    assert a.athlete_id!=b.athlete_id
    assert a==build_calendar_constraint_context(week,ctx,cfg) and week.model_dump_json()==before
    altered=week.model_copy(update={"sessions":(week.sessions[0].model_copy(update={"target_duration_minutes":40}),)})
    assert build_calendar_constraint_context(altered,ctx,cfg).input_week_fingerprint!=a.input_week_fingerprint
    with pytest.raises(ValidationError): a.session_count=99


def test_observational_integration_preserves_all_6_2_fields(sample, monkeypatch):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"]*2,[0,2])
    baseline=[]; result=wd.distribute_week(week,ctx,cfg,diagnostics_observer=baseline.append)
    original=wd.build_calendar_constraint_context
    monkeypatch.setattr(wd,"build_calendar_constraint_context",lambda *a,**k:None)
    without=[]; same=wd.distribute_week(week,ctx,cfg,diagnostics_observer=without.append)
    assert result.model_dump_json()==same.model_dump_json()
    assert baseline[0].model_dump(exclude={"constraint_context"})==without[0].model_dump(exclude={"constraint_context"})
    assert baseline[0].constraint_context.score_terms==score_term_names(ctx)
    monkeypatch.setattr(wd,"build_calendar_constraint_context",original)


def test_observation_disabled_does_not_build_context(sample,monkeypatch):
    ctx,week,cfg=fixture_week(sample,["RUN_EASY"],[0])
    def fail(*a,**k): raise AssertionError("context must stay observational")
    monkeypatch.setattr(wd,"build_calendar_constraint_context",fail)
    wd.distribute_week(week,ctx,cfg)
