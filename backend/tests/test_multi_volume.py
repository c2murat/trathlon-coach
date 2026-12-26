"""V2 history, block continuity and persistence, entirely synthetic."""
from datetime import timedelta
from uuid import uuid4

import pytest

from app.application.planning_context import _ObservedSession
from app.application.preview_evaluation import capture_preview_evidence, observe_preview
from app.domains.planning.hybrid_volume import HybridVolumeConfig, summarize_history
from app.domains.planning.multi_volume import with_horizons, _evidence, _split, apply_horizons
from tests.test_hybrid_volume import scenario, compare_input, inputs


def samples(ctx, sport, weeks):
    return [_ObservedSession(None, ctx.request.planning_date - timedelta(days=7*w+i+1),
                             sport, minutes * 60, 1000, None)
            for w, values in enumerate(weeks) for i, minutes in enumerate(values)]


def config(ctx, rows):
    day = ctx.request.planning_date
    return with_horizons(HybridVolumeConfig(version="test", algorithm_version="test",
        athlete_id=ctx.request.athlete_id, as_of=day, profiles=summarize_history(rows, day)), rows)


@pytest.fixture(scope="module")
def reduced():
    ctx, _ = scenario()
    rows = (samples(ctx, "running", [[90], [37], [63, 38], [33, 90]] + [[65, 34, 30]] * 48)
            + samples(ctx, "cycling", [[67, 54], [], [74], [136]] + [[100, 55]] * 48)
            + samples(ctx, "swimming", [[45], [23, 23], [28], [25]] + [[30, 30]] * 48))
    return ctx, rows, compare_input(ctx, rows, multi=True)


def test_missing_week_is_not_zero_and_outlier_is_not_a_long_target(reduced):
    ctx, rows, _ = reduced
    cfg = config(ctx, rows)
    bike = _evidence(cfg.horizons[1], 2)
    assert cfg.profiles[1].weekly == 74
    assert (bike["active"], bike["weekly"], bike["long"]) == (3, 121, 74)
    assert bike["supported"] == 155


@pytest.mark.parametrize("weeks", [([[35]] + [[]] * 51), ([[]] * 4 + [[150, 40]] * 48),
                                    ([[]] + [[35, 40]] * 51), ([[50], [50]] + [[]] * 50)])
def test_beginner_old_only_and_gaps_do_not_authorize_progression(reduced, weeks):
    ctx, _, (_, shadow, _) = reduced
    cfg = config(ctx, samples(ctx, "running", weeks))
    intent = shadow.weeks[0].intent
    result = apply_horizons(ctx, inputs(ctx)[1].budgets[0], intent, cfg, {}, 5)
    for session in result.session_intents:
        if session.sport == "running":
            evidence = {v.name: v.value for v in session.progression.decisions[-1].inputs}
            assert not evidence["reliable"]
            assert evidence["minutes"] == evidence["reference"]


def test_history_cutoff_and_athlete_scope(reduced):
    ctx, rows, (_, shadow, _) = reduced
    extra = samples(ctx, "running", [[200]])[0]
    original = config(ctx, rows)
    for age in (-1, 0, 366):
        extra.local_date = ctx.request.planning_date - timedelta(days=age)
        assert config(ctx, rows + [extra]) == original
    with pytest.raises(ValueError, match="HISTORY_SCOPE"):
        apply_horizons(ctx, inputs(ctx)[1].budgets[0], shadow.weeks[0].intent,
                       original.model_copy(update={"athlete_id": uuid4()}), {}, 0)


def test_corroborate_frequency_without_transferring_old_capacity(reduced):
    ctx = reduced[0]
    history = [[45]] * 10 + [[55, 30]] * 2 + [[]] + [[70, 40]] * 12
    def support(weeks):
        return _evidence(config(ctx, samples(ctx, "running", weeks)).horizons[0], 2)["supported"]
    assert support(history) is None
    assert support(history + [[180, 90]] * 20) == 85


def test_redistribution_progression_and_recovery(reduced):
    ctx, _, (artifact, shadow, drafts) = reduced
    weeks = [w.intent.session_intents for w in shadow.weeks]
    runs = lambda group: [s for s in group if s.sport == "running"]
    assert sorted(s.target_duration_minutes for s in runs(weeks[0])) == [20, 20, 50]
    assert sum(s.target_duration_minutes for s in weeks[0] if s.sport == "cycling") == 121
    assert sum(s.target_duration_minutes for s in weeks[0] if s.sport == "swimming") == 40
    longs = [s.target_duration_minutes for w in weeks for s in runs(w) if s.role == "RUN_LONG"]
    assert longs[3] < longs[2] < max(longs[4:8])
    assert all(s.target_duration_minutes == s.progression.final_legacy_minutes
               for w in weeks for s in w if s.sport == "strength")
    assert all(p.workout.buildable for p in artifact.sessions if p.prescription.discipline != "competition")
    payload = capture_preview_evidence(artifact, shadow, drafts)
    result = observe_preview(artifact, artifact.plan_start, evidence=payload)
    decisions = result["week"]["duration_decisions"]
    assert len(decisions) == 7
    assert sum("28 días" in row["explanation"] for row in decisions) == 3
    assert any("Conflicto" in row["explanation"] for row in decisions)


def test_omitted_long_does_not_inflate_taper(reduced):
    easy = next(s for s in reduced[2][1].weeks[0].intent.session_intents if s.role == "RUN_EASY")
    assert _split([easy.model_copy(update={"target_duration_minutes": 45})], 90, 63, 20, 3) == {0: 20}


def test_new_preview_only_with_both_settings_and_readable_after_reversal(monkeypatch, reduced):
    from sqlalchemy.orm import Session
    from app.application import planning_preview as service
    from app.core.settings import Settings
    from tests.test_planning_preview_application import seeded

    ctx, rows, (artifact, _, _) = reduced
    engine, _, _, uid, _ = seeded(artifact)
    def assemble(self, request, *, include_capability, history_observer, extended_history):
        assert extended_history and request.athlete_id == ctx.request.athlete_id
        history_observer(rows)
        return ctx
    monkeypatch.setattr(service.PlanningContextAssembler, "assemble", assemble)
    monkeypatch.setenv("TC_HYBRID_VOLUME_ENABLED", "true")
    monkeypatch.setenv("TC_HYBRID_VOLUME_POLICY", "multi")
    monkeypatch.setattr(service, "get_settings", lambda: Settings(_env_file=None))
    with Session(engine) as db:
        app = service.PlanningPreviewApplication(db)
        row = app.generate(request=ctx.request, user_id=uid)
        monkeypatch.setenv("TC_HYBRID_VOLUME_ENABLED", "false")
        db.expire_all()
        assert row.status == "pending"
        assert "HYBRID_VOLUME_V2" in app.artifact(row).model_dump_json()
    engine.dispose()
