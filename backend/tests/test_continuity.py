from datetime import timedelta
from types import SimpleNamespace

import pytest
from app.application.preview_evaluation import (capture_preview_evidence, configured_policy,
                                                observe_preview, stored_policy)
from app.core.settings import Settings
from app.domains.planning.multi_volume import with_horizons, continuity_bounds, _evidence
from app.domains.planning.hybrid_volume import HybridVolumeConfig, summarize_history
from tests.test_multi_volume import samples
from tests.test_hybrid_volume import scenario, compare_input


def bounds(ctx, rows, shift=0, index=0):
    day = ctx.request.planning_date + timedelta(days=shift)
    config = HybridVolumeConfig(version="test", algorithm_version="test",
        athlete_id=ctx.request.athlete_id, as_of=day, profiles=summarize_history(rows, day))
    h = with_horizons(config, rows, continuity=True).horizons[index]
    return continuity_bounds(h, _evidence(h, 2), 20)


@pytest.mark.parametrize("age", [7, 28, 90, 180, 365])
def test_expiry_never_restores_generic_long(age):
    ctx, _ = scenario()
    rows = samples(ctx, "running", [[55], [30], [65], [40]])
    before, after = [bounds(ctx, rows, n) for n in (age-1, age)]
    assert before[f"days{age}"] == 1 and after[f"days{age}"] == 0
    assert after["anchored_weekly"] <= before["anchored_weekly"]
    if age == 7:
        assert after["state"] == "GAP" and after["anchored_long"] == before["anchored_long"]


def test_return_and_time_only_scope():
    ctx, _ = scenario()
    rows = samples(ctx, "running", [[30]] + [[]]*4 + [[150]])
    assert bounds(ctx, rows)["state"] == "RETURN"
    rows[0].distance = None
    assert bounds(ctx, rows)["state"] == "STALE"
    rows[0].sport = "cycling"
    assert bounds(ctx, rows, index=1)["time_only"] == 1
    rows[0].commute = True
    assert bounds(ctx, rows, index=1)["state"] == "UNKNOWN"


def test_capture_survives_server_change():
    ctx, rows = scenario()
    art, shadow, drafts = compare_input(ctx, rows, continuity=True)
    evidence = capture_preview_evidence(art, shadow, drafts, policy="HYBRID_VOLUME_V3")
    row = SimpleNamespace(artifact_fingerprint=art.fingerprint, athlete_profile_id=art.athlete_id,
                          artifact=art.model_dump(mode="json"))
    assert stored_policy(row, evidence) == stored_policy(row, None) == "HYBRID_VOLUME_V3"
    assert configured_policy(Settings(_env_file=None, hybrid_volume_enabled=False)) == "LEGACY"
    week = observe_preview(art, shadow.weeks[1].intent.week_start, evidence=evidence)["week"]
    assert any("365" in d["explanation"] for d in week["duration_decisions"])
    with pytest.raises(ValueError):
        Settings(_env_file=None, hybrid_volume_policy="typo")


def test_full_coverage_uses_both_central_weeks_and_gap_freezes():
    ctx, _ = scenario()
    rows = samples(ctx, "running", [[90, 37], [38], [63], [90, 33]])
    for shift in (0, 6, 7, 8):
        result = bounds(ctx, rows, shift)
        assert result["anchored_weekly"] == 93
        assert result["anchored_long"] == 76


def test_v3_generation_and_short_tempo_observation(monkeypatch):
    from sqlalchemy.orm import Session
    from app.application import planning_preview as service
    from app.application.planning_observation_storage import preview_evidence
    from tests.test_planning_preview_application import seeded

    ctx, rows = scenario()
    rows = [r for r in rows if r.sport != "cycling"] + samples(ctx, "cycling", [[60]]*4)
    engine, _, _, uid, _ = seeded(compare_input(ctx)[0])

    def assemble(self, request, *, include_capability, history_observer, extended_history):
        assert extended_history
        history_observer(rows)
        return ctx

    monkeypatch.setattr(service.PlanningContextAssembler, "assemble", assemble)
    monkeypatch.setattr(service, "get_settings", lambda: Settings(_env_file=None,
        hybrid_volume_enabled=True, hybrid_volume_policy="continuity"))
    with Session(engine) as db:
        app = service.PlanningPreviewApplication(db)
        row = app.generate(request=ctx.request, user_id=uid)
        artifact = app.artifact(row)
        evidence = preview_evidence(db, row.id)
        assert evidence["policy"] == stored_policy(row, evidence) == "HYBRID_VOLUME_V3"
        tempo = next(s.prescription for s in artifact.sessions
                     if s.prescription.session_type.value == "BIKE_TEMPO")
        assert tempo.target_duration_minutes == 20
        result = observe_preview(artifact, tempo.weekly_budget_start, evidence=evidence)
        assert any("versión corta" in note for note in result["week"]["limitations"])
    engine.dispose()


def test_new_duration_only_ride_cannot_rotate_completed_weeks():
    ctx, _ = scenario()
    rows = samples(ctx, "cycling", [[54, 67], [], [74], [136]])
    for r in rows:
        r.local_date -= timedelta(days=5)
    extra = samples(ctx, "cycling", [[43]])[0]
    extra.distance = 0
    before, after = [bounds(ctx, h, index=1) for h in (rows, rows+[extra])]
    assert after["last"] == 1 and after["anchor"] == 6 and after["time_only"] == 1
    assert before["anchored_weekly"] == after["anchored_weekly"] == 121


def test_server_policy_is_not_historical_evidence():
    from app.core.settings import get_settings
    from tests.test_preview_evaluation import configured
    client, session, preview_id, _ = configured()
    try:
        client.app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None,
            hybrid_volume_enabled=True, hybrid_volume_policy="continuity", planning_evaluation_enabled=False)
        response = client.get(f"/planning/previews/{preview_id}/evaluation?availability_only=true").json()
        assert response["status"] == "DISABLED"
        assert response["server_policy"] == "HYBRID_VOLUME_V3"
        assert response["stored_policy"] is None
    finally:
        session.close()


def test_sparse_and_contradictory_evidence():
    ctx, _ = scenario()
    assert bounds(ctx, samples(ctx, "running", [[180]]))["anchored_long"] == 20
    rows = samples(ctx, "running", [[100, 50]] * 4 + [[30, 25]] * 8)
    assert bounds(ctx, rows)["state"] == "DIVERGENT"
