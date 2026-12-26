from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.application.preview_evaluation import observe_preview, capture_preview_evidence
from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.recovery import stabilize, window
from app.domains.planning.season_structure import SeasonPhase
from tests.test_season_continuity import season_case
from tests.test_hybrid_volume import compare_input, scenario


@pytest.mark.parametrize("priority", ["A", "B", "C"])
def test_daily_precedence_and_no_custom_refill(priority):
    ctx = season_case(priority)
    _, history = scenario()
    art, shadow, drafts = compare_input(ctx, history, recovery=True)
    evidence = capture_preview_evidence(art, shadow, drafts, policy="HYBRID_VOLUME_V5")
    event = ctx.goals[0].event_date
    assert len(art.season_structure.competition_markers) == 2
    for week in shadow.weeks:
        i = week.intent
        assert all(c.sessions <= ctx.preferences.discipline_sessions_per_week[c.sport]
                   for c in i.desired_composition)
        if i.week_start <= event + timedelta(days=1) <= i.week_end:
            notes = observe_preview(art, i.week_start, evidence=evidence)["week"]["limitations"]
            assert any("Descanso reservado" in n for n in notes)
    for pair in art.sessions:
        s = pair.prescription
        if s.discipline == "competition":
            continue
        assert s.date != event + timedelta(days=1)
        assert not (s.key_session and s.date == event - timedelta(days=1))
        if s.session_type.name.endswith("RECOVERY"):
            assert s.phase.value == "RECOVERY" and s.intensity.name == "EASY"
            assert s.target_duration_minutes == 20
            assert not any(n.kind == "repeat" for n in pair.workout.definition.steps)
        if event < s.date <= event + timedelta(days={"A":7,"B":3,"C":1}[priority]):
            assert s.session_type.name == "BIKE_RECOVERY"


@pytest.mark.parametrize("phase", [SeasonPhase.BASE, SeasonPhase.MAINTENANCE])
def test_frequency_tie_break_and_material_change(phase):
    previous = dict(cycling=2, running=2, strength=2, swimming=1)
    proposed = dict(previous, cycling=3, running=1)
    def mix(bike, run):
        budget = SimpleNamespace(available_days_in_horizon=7, competition_goal_ids=(),
            dominant_phase=phase, disciplines=[
                SimpleNamespace(discipline=s, target_share=Decimal(v))
                for s,v in (("cycling",bike),("running",run))])
        return stabilize(previous, proposed, budget, SimpleNamespace(horizons=()), {})
    assert mix(".42",".27")["running"] == 2
    assert mix(".54",".15")["cycling"] == 3


def test_observed_day_load_and_unknown_are_distinct():
    ctx = season_case("C")
    event = ctx.request.planning_date - timedelta(days=1)
    goal = ctx.goals[0].model_copy(update=dict(event_date=event,status="completed"))
    cfg = SimpleNamespace(horizons=())
    unknown = list(window(ctx, goal, 1, cfg))
    assert unknown[0].source == "completed_unknown_load"
    sample = SimpleNamespace(local_date=event, commute=False, load=Decimal("9999"))
    observed = list(window(ctx, goal, 1, cfg, [sample]))
    assert observed[0].source == "observed_day"
    assert not observed[0].active
    assert observed[0].demand != "within_history"


def test_consecutive_events_keep_event_dates_and_union_of_protections():
    ctx = season_case("B")
    first, last = ctx.goals
    last = last.model_copy(update={"event_date": first.event_date + timedelta(days=1)})
    ctx = ctx.model_copy(update={"goals": (first,last), "request":ctx.request.model_copy(
        update={"horizon_end_date":last.event_date + timedelta(days=7)})})
    ctx = ctx.model_copy(update={"fingerprint":context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))})
    art, _, _ = compare_input(ctx, scenario()[1], recovery=True)
    assert {s.prescription.date for s in art.sessions if s.prescription.discipline=="competition"} == {
        first.event_date, last.event_date}
    assert not any(s.prescription.date == last.event_date + timedelta(days=1) for s in art.sessions)


def test_preview_application_uses_recent_completed_goal_and_reverses(monkeypatch):
    from sqlalchemy.orm import Session
    from app.application import planning_preview as service
    from app.core.settings import Settings
    from app.db.models import CompetitionGoal, PlanningPreviewEvidence
    from tests.test_planning_preview_application import seeded

    ctx, rows = scenario()
    engine, _, athlete, uid, _ = seeded(compare_input(ctx)[0])

    def assemble(self, request, *, include_capability, history_observer=None, extended_history=False):
        if history_observer:
            assert extended_history
            history_observer(rows)
        return ctx

    monkeypatch.setattr(service.PlanningContextAssembler, "assemble", assemble)
    with Session(engine) as db:
        db.add(CompetitionGoal(athlete_profile_id=athlete, created_by_user_id=uid,
            name="Past", priority="B", event_category="running", event_format="test",
            event_date=ctx.request.start_date - timedelta(days=1), timezone="UTC", status="completed"))
        db.flush()
        service_instance = service.PlanningPreviewApplication(db)
        fingerprints = []
        for enabled in (False, True, False):
            settings = Settings(_env_file=None, hybrid_volume_enabled=enabled, hybrid_volume_policy="recovery")
            monkeypatch.setattr(service, "get_settings", lambda: settings)
            preview = service_instance.generate(request=ctx.request, user_id=uid)
            artifact = service_instance.artifact(preview)
            fingerprints.append(artifact.fingerprint)
            if enabled:
                assert db.get(PlanningPreviewEvidence, preview.id).payload["policy"] == "HYBRID_VOLUME_V5"
                assert all(p.prescription.date >= ctx.request.start_date + timedelta(days=3) for p in artifact.sessions)
                assert "completed_unknown_load" in artifact.model_dump_json()
        assert fingerprints[0] == fingerprints[2] != fingerprints[1]
    engine.dispose()
