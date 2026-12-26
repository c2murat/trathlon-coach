"""Synthetic, date-bounded comparisons. No application database is needed."""
from collections import Counter
from datetime import timedelta
from uuid import uuid4

import pytest

from app.application.planning_context import _ObservedSession
from app.application.preview_evaluation import capture_preview_evidence, observe_preview
from app.core.settings import Settings
from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.hybrid_volume import HybridVolumeConfig, summarize_history
from app.domains.planning.intent_workouts import IntentWorkoutBuild
from app.domains.planning.preview import build_preview_artifact
from app.domains.planning.weekly_intent import build_session_plan_with_intent
from app.domains.planning.workout_builder import WorkoutBuilderConfig, workout_duration_seconds
from tests.test_planning_quality_integration import custom_context, CUSTOM
from tests.test_structural_weekly_intent import inputs


def scenario(count=9, run_day=5):
    prefs = dict(CUSTOM, running=count - 6)
    ctx = custom_context(target_sessions_per_week=count, discipline_sessions_per_week=prefs,
                         preferred_long_run_day=run_day)
    goal = ctx.goals[0]
    segments = tuple(s.model_copy(update={"distance_m": {"run": 21100, "bike": 84000,
                                                          "swim": 1900}[s.sport]}) for s in goal.segments)
    times = {"running": (110, 53, 53), "cycling": (155, 78), "swimming": (45, 40)}
    rows = [_ObservedSession(None, ctx.request.planning_date - timedelta(days=7*w+i+1),
                             sport, minutes*60, 1000, None)
            for w in range(4) for sport, durations in times.items() for i, minutes in enumerate(durations)]
    windows = []
    for window in ctx.training.windows:
        sports = []
        for sport in window.sports:
            if sport.sport in times:
                values = times[sport.sport]
                weeks = window.days // 7
                sport = sport.model_copy(update=dict(activity_count=len(values)*weeks,
                    training_days=len(values)*weeks, duration_seconds=sum(values)*60*weeks,
                    longest_duration_seconds=max(values)*60))
            sports.append(sport)
        windows.append(window.model_copy(update={"sports": tuple(sports)}))
    ctx = ctx.model_copy(update={"goals": (goal.model_copy(update={"segments": segments}),),
                                 "training": ctx.training.model_copy(update={"windows": tuple(windows)})})
    return ctx.model_copy(update={"fingerprint": context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))}), rows


def compare_input(ctx, rows=None, *, multi=False, continuity=False, progressive=False, recovery=False):
    season, budgets, config = inputs(ctx)
    if rows is not None:
        config = HybridVolumeConfig(**config.model_dump(), athlete_id=ctx.request.athlete_id,
            as_of=ctx.request.planning_date, profiles=summarize_history(rows, ctx.request.planning_date))
        if multi or continuity or progressive or recovery:
            from app.domains.planning.multi_volume import with_horizons
            config = with_horizons(config, rows, continuity=continuity, progressive=progressive, recovery=recovery)
    content = IntentWorkoutBuild(ctx, WorkoutBuilderConfig(version="test", algorithm_version="test"))
    plan, shadow, structure = build_session_plan_with_intent(ctx, season, budgets, config,
        workout_observer=content.prepare, coherent_volume=True)
    drafts = content.finish(plan, structure)
    artifact = build_preview_artifact(athlete_id=ctx.request.athlete_id, timezone_name=ctx.request.timezone_name,
        context_fingerprint_value=ctx.fingerprint, season=season, budgets=budgets, session_plan=plan, goals=(),
        workout_drafts=drafts, algorithm_version="test", configuration_version="test",
        structural_planning=content.annotate(structure))
    return artifact, shadow, content.drafts


@pytest.fixture(scope="module")
def comparison():
    ctx, rows = scenario()
    return compare_input(ctx), compare_input(ctx, rows)


def test_robust_history_excludes_future_commutes_and_isolated_records():
    ctx, rows = scenario()
    day = ctx.request.planning_date
    expected = summarize_history(rows, day)
    for age in (-1, 0, 29, 1):
        extra = _ObservedSession(None, day-timedelta(days=age), "running", 40000, 1000, None, commute=age == 1)
        assert summarize_history(rows+[extra], day) == expected
    rows[0].duration = 40000
    assert summarize_history(rows, day)[0].long == 110
    assert not summarize_history([r for r in rows if (day-r.local_date).days > 7], day)[0].recent


def test_hybrid_changes_repeated_limits_with_evidence(comparison):
    old, new = comparison
    def minutes(result, role):
        return {s.target_duration_minutes for w in result[1].weeks for s in w.intent.session_intents if s.role == role}
    for role, limit in (("RUN_LONG", 94), ("RUN_EASY", 45), ("BIKE_ENDURANCE", 60)):
        assert limit in minutes(old, role)
        assert max(minutes(new, role)) > limit
    assert max(minutes(new, "RUN_LONG")) <= 110
    assert not Settings(_env_file=None, hybrid_volume_enabled=False).hybrid_volume_enabled


def test_hybrid_preserves_frequency_strength_and_budget(comparison):
    old, new = comparison
    for a, b in zip(old[1].weeks, new[1].weeks, strict=True):
        assert a.intent.weekly_load_budget == b.intent.weekly_load_budget
        assert Counter(s.sport for s in a.intent.session_intents) == Counter(s.sport for s in b.intent.session_intents)
        assert [s for s in a.intent.session_intents if s.sport == "strength"] == [
            s for s in b.intent.session_intents if s.sport == "strength"]
        for s in b.intent.session_intents:
            if s.sport == "strength":
                continue
            d = next(x for x in s.progression.decisions if x.code == "HYBRID_VOLUME_V1")
            values = {v.name: v.value for v in d.inputs}
            if values["basis"] in {"ROLE", "PROTECTED"}:
                assert values["minutes"] == values["reference"]
    for pair in new[0].sessions:
        if pair.prescription.discipline != "competition":
            assert pair.workout.buildable
            assert workout_duration_seconds(pair.workout.definition) == pair.prescription.target_duration_minutes * 60


def test_duration_explanation_survives_evidence_roundtrip(comparison):
    artifact, shadow, drafts = comparison[1]
    payload = capture_preview_evidence(artifact, shadow, drafts)
    result = observe_preview(artifact, shadow.weeks[0].intent.week_start, evidence=payload)
    assert len(result["week"]["duration_decisions"]) == 7
    assert "28 días" in result["week"]["duration_decisions"][0]["explanation"]
    assert "duration_decisions" not in observe_preview(comparison[0][0], shadow.weeks[0].intent.week_start)["week"]


def test_wrong_athlete_never_consumes_history():
    ctx, rows = scenario()
    season, budgets, cfg = inputs(ctx)
    cfg = HybridVolumeConfig(**cfg.model_dump(), athlete_id=uuid4(), as_of=ctx.request.planning_date,
                             profiles=summarize_history(rows, ctx.request.planning_date))
    with pytest.raises(ValueError, match="HYBRID_HISTORY_SCOPE_MISMATCH"):
        build_session_plan_with_intent(ctx, season, budgets, cfg, coherent_volume=True)


def test_preview_generation_opt_in_and_reversal_in_memory(monkeypatch, comparison):
    from sqlalchemy.orm import Session
    from app.application import planning_preview as service
    from tests.test_planning_preview_application import seeded

    ctx, rows = scenario()
    engine, _, _, uid, _ = seeded(comparison[0][0])
    def assemble(self, request, *, include_capability, history_observer=None):
        if history_observer:
            history_observer(rows)
        return ctx
    monkeypatch.setattr(service.PlanningContextAssembler, "assemble", assemble)
    with Session(engine) as db:
        app = service.PlanningPreviewApplication(db)
        fingerprints = []
        for enabled in (False, True, False):
            monkeypatch.setattr(service, "get_settings", lambda: Settings(_env_file=None, hybrid_volume_enabled=enabled))
            row = app.generate(request=ctx.request, user_id=uid)
            assert row.status == "pending"
            artifact = app.artifact(row)
            fingerprints.append(artifact.fingerprint)
            assert ("HYBRID_VOLUME_V1" in artifact.model_dump_json()) is enabled
        assert fingerprints[0] == fingerprints[2] != fingerprints[1]
    engine.dispose()


def test_sparse_eight_session_history_does_not_authorize_growth():
    ctx, _ = scenario(8)
    artifact, shadow, _ = compare_input(ctx, [])
    assert len(artifact.session_plan.weeks[0].sessions) == 8
    for week in shadow.weeks:
        for s in week.intent.session_intents:
            assert s.target_duration_minutes == s.progression.final_legacy_minutes


def test_reduced_budget_and_partial_week_prevent_growth(comparison):
    from app.domains.planning.hybrid_volume import individualize
    ctx, rows = scenario()
    _, budgets, config = inputs(ctx)
    cfg = HybridVolumeConfig(**config.model_dump(), athlete_id=ctx.request.athlete_id,
                             as_of=ctx.request.planning_date, profiles=summarize_history(rows, ctx.request.planning_date))
    intent = comparison[0][1].weeks[0].intent
    for update in ({"target_load": None}, {"available_days_in_horizon": 3},
                   {"competition_reserved_capacity": True}, {"target_load": 0}):
        result = individualize(ctx, budgets.budgets[0].model_copy(update=update), intent, cfg, {})
        for original, new in zip(intent.session_intents, result.session_intents, strict=True):
            assert new.target_duration_minutes <= original.target_duration_minutes


def test_extra_ride_is_not_squeezed_into_residual_minutes(comparison):
    from app.domains.planning.hybrid_volume import individualize
    ctx, rows = scenario()
    _, budgets, config = inputs(ctx)
    history = [r for r in rows if r.sport != "cycling"]
    for week in range(4):
        history.append(_ObservedSession(None, ctx.request.planning_date - timedelta(days=1 + week*7),
                                        "cycling", 74*60, 20000, None))
    cfg = HybridVolumeConfig(**config.model_dump(), athlete_id=ctx.request.athlete_id,
                             as_of=ctx.request.planning_date, profiles=summarize_history(history, ctx.request.planning_date))
    seen = False
    for w, budget in zip(comparison[0][1].weeks, budgets.budgets, strict=True):
        intent = w.intent
        result = individualize(ctx, budget, intent, cfg, {"cycling": 151})
        for original, new in zip(intent.session_intents, result.session_intents, strict=True):
            if new.sport != "cycling":
                continue
            assert new.target_duration_minutes == original.target_duration_minutes
            if new.role == "BIKE_ENDURANCE":
                seen = True
                assert new.target_duration_minutes == 60
    assert seen
