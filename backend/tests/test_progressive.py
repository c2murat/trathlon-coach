"""Phase and continuity regression checks, with synthetic history only."""
import pytest

from app.application.preview_evaluation import capture_preview_evidence, observe_preview, configured_policy
from app.core.settings import Settings
from app.domains.planning.workout_builder import workout_duration_seconds
from tests.test_hybrid_volume import scenario, compare_input
from tests.test_multi_volume import samples


@pytest.fixture(scope="module")
def comparison():
    ctx, _ = scenario()
    rows = (samples(ctx, "running", [[70]] * 4 + [[62, 32, 30]] * 45)
            + samples(ctx, "cycling", [[80]] * 4 + [[115, 58]] * 45)
            + samples(ctx, "swimming", [[], [45], [45], [45]] + [[30, 30]] * 45))
    return compare_input(ctx, rows, continuity=True), compare_input(ctx, rows, progressive=True)


def decisions(week):
    for session in week.intent.session_intents:
        for reason in session.progression.decisions:
            if reason.code == "HYBRID_VOLUME_V4":
                yield session, {v.name:v.value for v in reason.inputs}


def test_selection_and_reversal():
    for enabled, selector, expected in (
        (False, "progressive", "LEGACY"), (True, "recent", "HYBRID_VOLUME_V1"),
        (True, "multi", "HYBRID_VOLUME_V2"), (True, "continuity", "HYBRID_VOLUME_V3"),
        (True, "progressive", "HYBRID_VOLUME_V4")):
        assert configured_policy(Settings(_env_file=None, hybrid_volume_enabled=enabled,
                                          hybrid_volume_policy=selector)) == expected


def test_only_project_with_support(comparison):
    old, new = comparison
    assert "HYBRID_VOLUME_V4" not in old[0].model_dump_json()
    assert any(d["margin"] > 0 for w in new[1].weeks for _, d in decisions(w))
    for before, after in zip(old[1].weeks, new[1].weeks, strict=True):
        assert before.intent.resolved_sessions == after.intent.resolved_sessions
        assert before.intent.weekly_load_budget == after.intent.weekly_load_budget
        for session, d in decisions(after):
            assert session.sport != "strength"
            assert d["anchored_weekly"] <= d["allowance"] <= d["projected_ceiling"]
            assert d["minutes"] == session.target_duration_minutes
            if d["hold"] or (d["state"] == "GAP" and d["block"] == 1):
                assert d["margin"] == 0
            if d["deload"] or d["hold"]:
                assert d["stage"] == 0
            if d["previous"] and session.role.endswith("_LONG") and d["deload"]:
                assert d["minutes"] <= d["previous"]


def test_workout_binding_and_explanation(comparison):
    _, (art, shadow, drafts) = comparison
    for pair in art.sessions:
        if pair.prescription.discipline != "competition":
            assert workout_duration_seconds(pair.workout.definition) == 60 * pair.prescription.target_duration_minutes
    evidence = capture_preview_evidence(art, shadow, drafts, policy="HYBRID_VOLUME_V4")
    week = observe_preview(art, shadow.weeks[1].intent.week_start, evidence=evidence)["week"]
    text = " ".join(d["explanation"] for d in week["duration_decisions"])
    assert "Proyección" in text and "Ahora" in text and "depende de completar" in text


def test_short_tempo_preserves_transitions_and_is_explicit():
    ctx, _ = scenario()
    art, shadow, drafts = compare_input(ctx, [], progressive=True)
    pair = next(p for p in art.sessions if p.prescription.session_type.value.endswith("_TEMPO"))
    assert pair.prescription.target_duration_minutes == 20
    warm, repeat, cool = pair.workout.definition.steps
    assert warm.duration.seconds == cool.duration.seconds == 300
    assert repeat.repetitions == 2
    assert [s.duration.seconds for s in repeat.steps] == [180, 120]
    assert all(d["margin"] == 0 for w in shadow.weeks for _, d in decisions(w))
    evidence = capture_preview_evidence(art, shadow, drafts, policy="HYBRID_VOLUME_V4")
    week = observe_preview(art, pair.prescription.weekly_budget_start, evidence=evidence)["week"]
    assert any("Tempo breve" in d["explanation"] for d in week["duration_decisions"])


def test_quality_slot_and_long_cannot_duplicate_intensity(comparison):
    _, (art, shadow, _) = comparison
    for week, planned in zip(shadow.weeks, art.session_plan.weeks, strict=True):
        trace = planned.quality_selection_trace
        if trace and trace[0].algorithm_version == "HYBRID_VOLUME_V4":
            chosen = [t for t in trace if t.selected]
            assert len(chosen) == 1
            assert chosen[0].quality_debt == max(t.quality_debt for t in trace)
        for session, d in decisions(week):
            if session.role.endswith("_LONG") and d["steady_long"]:
                for pair in art.sessions:
                    s = pair.prescription
                    if s.weekly_budget_start == planned.week_start and s.session_type.value == session.role:
                        assert all(node.kind != "repeat" for node in pair.workout.definition.steps)
