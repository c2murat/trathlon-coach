"""Synthetic multi-event controls. No writes or application database."""
from datetime import timedelta
from uuid import uuid4

import pytest

from app.application.preview_evaluation import observe_preview, capture_preview_evidence
from app.domains.planning.contracts import context_fingerprint
from tests.test_hybrid_volume import compare_input, scenario
from tests.test_planning_quality_integration import custom_context
from tests.test_structural_weekly_intent import inputs


def season_case(priority, custom=True):
    counts = dict(swimming=1, cycling=2, running=2, strength=2) if custom else None
    ctx = custom_context(target_sessions_per_week=7, max_sessions_per_week=7,
                         discipline_sessions_per_week=counts)
    start = ctx.request.start_date
    goal = ctx.goals[0]
    swim, bike, run = goal.segments
    first = goal.model_copy(update=dict(competition_goal_id=uuid4(), priority=priority,
        category="duathlon", event_date=start + timedelta(days=19),
        segments=tuple(s.model_copy(update=dict(position=i, distance_m=d))
                       for i, (s, d) in enumerate(((run, 5000), (bike, 20000), (run, 2500)), 1))))
    last = goal.model_copy(update=dict(priority="A", event_date=start + timedelta(days=124),
        segments=tuple(s.model_copy(update=dict(distance_m=d))
                       for s, d in zip((swim, bike, run), (1900, 84000, 21100), strict=True))))
    request = ctx.request.model_copy(update=dict(horizon_end_date=last.event_date,
        goal_ids=(first.competition_goal_id, last.competition_goal_id)))
    ctx = ctx.model_copy(update=dict(goals=(first, last), request=request))
    return ctx.model_copy(update={"fingerprint":context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))})


@pytest.mark.parametrize("priority,role,taper,recovery", [
    ("A", "primary", 14, 7), ("B", "supporting", 7, 3), ("C", "training", 0, 1)])
def test_priority_windows_and_return_to_base(priority, role, taper, recovery):
    ctx = season_case(priority)
    season, _, _ = inputs(ctx)
    first, last = season.competition_markers
    assert (first.role, first.taper_days, first.recovery_days) == (role, taper, recovery)
    assert last.role == ("supporting" if priority == "A" else "primary")
    block = next(b for b in season.blocks if b.start_date == first.date + timedelta(days=1))
    assert block.phase.value == "RECOVERY"
    assert block.end_date == first.date + timedelta(days=recovery)
    assert any(b.phase.value == "BASE" and b.start_date == block.end_date + timedelta(days=1)
               for b in season.blocks)


@pytest.mark.parametrize("custom,progressive", [(False, False), (True, True)])
def test_frequency_evidence_and_recovery_disclosure(custom, progressive):
    ctx = season_case("B", custom)
    _, history = scenario()
    art, shadow, drafts = compare_input(ctx, history, continuity=True, progressive=progressive)
    before = art.model_dump_json()
    evidence = capture_preview_evidence(art, shadow, drafts)
    event = ctx.goals[0].event_date
    for row in shadow.weeks:
        i = row.intent
        if custom and i.phase in {"BUILD", "BASE", "SPECIFIC"} and not i.competition_sessions:
            assert {s.sport: s.sessions for s in i.desired_composition} == ctx.preferences.discipline_sessions_per_week
        if i.week_start <= event <= i.week_end or i.week_start == event + timedelta(days=2):
            week = observe_preview(art, i.week_start, evidence=evidence)["week"]
            text = " ".join(week["limitations"])
            assert "Recuperación poscompetición" in text
            assert ("Reparto personalizado" if custom else "reparto por deporte es automático") in text
            if i.week_start <= event <= i.week_end:
                assert "ocupa una plaza" in text
            else:
                assert "objetivo siguiente" in text
    assert art.model_dump_json() == before
