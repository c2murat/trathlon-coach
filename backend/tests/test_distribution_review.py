from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.settings import Settings
from app.domains.planning.distribution_review import Brick, prescribe, ranking
from app.domains.planning.session_planning import IntensityClass
from app.domains.planning.calendar_coordination import coordinate_week
from tests.test_compatible_double_sessions import pair_week
from tests.test_calendar_coordination import known
from tests.test_weekly_distribution import sample, fixture_week


def example(sports=("running","cycling"), category="triathlon", legs=("swim","bike","run"), capacity=2):
    ctx, week, _ = pair_week(sports,category,legs)
    windows = tuple(w.model_copy(update={"sports":tuple(
        s.model_copy(update={"activity_count":5,"longest_distance_m":10000}) for s in w.sports)})
        for w in ctx.training.windows)
    prefs = ctx.preferences.model_copy(update={"max_sessions_per_day":capacity,
        "target_sessions_per_week":None if capacity==3 else 6,
        "availability_slots":tuple(x.model_copy(update={"max_sessions":capacity}) for x in ctx.preferences.availability_slots)})
    ctx = ctx.model_copy(update={"training":ctx.training.model_copy(update={"windows":windows}),"preferences":prefs})
    week = week.model_copy(update={"sessions":tuple(s.model_copy(update={
        "intensity":IntensityClass.EASY, "target_load":Decimal("12.5"), "flexible":True,
        "related_goal_ids":(ctx.goals[0].competition_goal_id,)}) for s in week.sessions)})
    return week,ctx,SimpleNamespace(protection=(),allow_double_sessions=True)


@pytest.mark.parametrize("category,legs,expected",[
    ("triathlon",("swim","bike","run"),("cycling","running")),
    ("duathlon",("run","bike","run"),("running","cycling")),
    ("duathlon",("run","bike","run"),("running","cycling","running")),
    ("aquathlon",("swim","run"),("swimming","running"))])
def test_order_and_accounting(category,legs,expected):
    n=len(expected)
    week,ctx,cfg=example(tuple(reversed(expected)),category,legs,n)
    brick=prescribe(week,ctx,cfg,"SPECIFIC")
    assert brick and brick==prescribe(week,ctx,cfg,"SPECIFIC")
    assert tuple(p.sport for p in brick.components)==expected
    assert brick.sessions==len(week.sessions)==n and brick.minutes==30*n
    assert brick.allocated==Decimal("12.5")*n and brick.objective
    with pytest.raises(ValueError,match="BRICK_COMPONENT_ACCOUNTING"):
        Brick.model_validate({**brick.model_dump(),"minutes":10})
    if n==3:
        assert not prescribe(*example(expected,category,legs,2),"BUILD")


@pytest.mark.parametrize("phase",["TAPER","COMPETITION","RECOVERY","BASE"])
def test_coincidence_is_not_prescription(phase):
    assert not prescribe(*example(),phase)


@pytest.mark.parametrize("sport",["running","cycling","swimming"])
def test_no_single_sport_transition(sport):
    assert not prescribe(*example(category=sport),"BUILD")


def test_unknown_history_fixed_and_load():
    week,ctx,cfg=example()
    assert not prescribe(week,ctx.model_copy(update={"training":ctx.training.model_copy(update={"windows":()})}),cfg,"BUILD")
    def changed(**kw):
        return week.model_copy(update={"sessions":(week.sessions[0].model_copy(update=kw),week.sessions[1])})
    assert not prescribe(changed(flexible=False),ctx,cfg,"BUILD")
    assert not prescribe(changed(intensity=IntensityClass.HARD),ctx,cfg,"BUILD")
    assert not prescribe(changed(related_goal_ids=()),ctx,cfg,"BUILD")
    assert prescribe(changed(target_load=None),ctx,cfg,"BUILD").allocated is None
    assert not Settings(_env_file=None).distribution_review_enabled


@pytest.mark.parametrize("days,expected", [([5,6],1), ([5,6,4],2)])
def test_reorders_only_candidate_preserving_original(sample,days,expected):
    ctx,w,cfg=fixture_week(sample,["RUN_LONG","BIKE_LONG"],days)
    ctx=ctx.model_copy(update={"preferences":ctx.preferences.model_copy(update={
        "preferred_long_run_day":5,"preferred_long_bike_day":6,"preferred_rest_days":(0,)})})
    w=w.model_copy(update={"sessions":tuple(s.model_copy(update={"key_session":True}) for s in w.sessions)})
    bounds=known(w,ctx)
    original=w.model_dump_json()
    proposal,trace=coordinate_week(w,ctx,cfg,boundaries=bounds,candidate_rank=ranking(w,ctx,cfg,"BASE",bounds))
    assert not trace.after_conflicts
    assert (proposal.sessions[1].date-proposal.sessions[0].date).days==expected
    assert w.model_dump_json()==original
    assert all(s.date.weekday()!=0 for s in proposal.sessions)


def test_v5_capture_and_read_are_isolated():
    from app.application.preview_evaluation import capture_distribution, capture_preview_evidence, observe_preview
    from app.domains.planning.hybrid_volume import HybridVolumeConfig, summarize_history
    from app.domains.planning.multi_volume import with_horizons
    from tests.test_hybrid_volume import scenario, compare_input, inputs
    from datetime import timedelta

    ctx,rows=scenario()
    ctx=ctx.model_copy(update={"goals":(ctx.goals[0].model_copy(update={
        "event_date":ctx.request.start_date+timedelta(days=14)}),)})
    artifact,shadow,drafts=compare_input(ctx,rows,recovery=True)
    cfg=HybridVolumeConfig(**inputs(ctx)[2].model_dump(),athlete_id=ctx.request.athlete_id,
                           as_of=ctx.request.planning_date,profiles=summarize_history(rows,ctx.request.planning_date))
    cfg=with_horizons(cfg,rows,recovery=True)
    original=artifact.model_dump_json()
    payload=capture_preview_evidence(artifact,shadow,drafts,policy=cfg.policy)
    augmented=capture_distribution(artifact,ctx,cfg,shadow,payload)
    assert "distribution" not in payload and artifact.model_dump_json()==original
    assert augmented["snapshot"]!=payload["snapshot"]
    for week in artifact.session_plan.weeks:
        row=augmented["distribution"][str(week.week_start)]
        assert not row["activation_authorized"] and row["fallback"]=="V5"
        assert not row["evaluation"]["activation_authorized"]
        assert not row["hard"] and not row["integrity"]
        assert observe_preview(artifact,week.week_start,evidence=payload)==observe_preview(
            artifact,week.week_start,evidence=augmented)
