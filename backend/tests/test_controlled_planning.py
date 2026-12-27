from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.controlled_planning import eligibility, modes
from app.application.planning_context import PlanningContextAssembler
from app.application.planning_preview import (
    PlanningPreviewApplication, PlanningConflictReviewChangedError, PlanningPreviewFingerprintMismatchError,
)
from app.core.settings import Settings
from app.db.models import CompetitionGoal, CompetitionGoalSegment, TrainingPlan, PlannedTrainingSession
from app.domains.planning.engine_choice import EngineChoice
from tests.test_hybrid_volume import scenario, compare_input
from tests.test_planning_preview_application import seeded


def permissions(enabled=True):
    return Settings(_env_file=None, planning_selection_enabled=enabled, planning_v5_enabled=True,
                    planning_optimization_enabled=True)


def test_api_permissions_and_legacy_snapshot():
    from app.core.settings import get_settings
    from tests.test_planning_preview_api import client_fixture
    client, db, preview_id, source = client_fixture()
    try:
        client.app.dependency_overrides[get_settings] = lambda: permissions(False)
        assert client.get("/planning/previews/options").json()["modes"] == []
        assert client.post("/planning/previews", json=dict(start_date="2027-01-01",
            planning_date="2027-01-01", goal_ids=[str(source.goals[0].competition_goal_id)],
            engine={"mode":"optimized"})).status_code == 403
        client.app.dependency_overrides[get_settings] = lambda: permissions()
        assert ["classic","v5","optimized"] == client.get("/planning/previews/options").json()["modes"]
        assert modes(permissions().model_copy(update={"planning_v5_enabled":False})) == ("classic",)
        artifact = client.get(f"/planning/previews/{preview_id}").json()["artifact"]
        assert "engine" not in artifact and artifact["fingerprint"] == source.fingerprint
    finally:
        db.close()


def test_impossible_lock_never_becomes_flexible():
    ctx,_ = scenario()
    choice = EngineChoice(mode="v5",fixed_run=True)
    for day in (None,0):
        with pytest.raises(ValueError,match="FIXED_LONG_UNAVAILABLE"):
            choice.locks(ctx.preferences.model_copy(update={"preferred_long_run_day":day}))


def complete_boundary_fixture(monkeypatch, ctx):
    """Only this synthetic athlete has verified empty exterior weeks."""
    from decimal import Decimal
    from app.domains.planning.contracts import PerformanceSnapshot, context_fingerprint
    from app.domains.planning import calendar_coordination, distribution_review

    generated = calendar_coordination.generated_boundaries

    def covered(week, weeks, context):
        return tuple(b.model_copy(update={"coverage":"KNOWN_EMPTY"}) if b.coverage=="UNKNOWN" else b
                     for b in generated(week,weeks,context))

    for module in (calendar_coordination, distribution_review):
        monkeypatch.setattr(module, "generated_boundaries", covered)
    prefs = ctx.preferences.model_copy(update=dict(
        preferred_rest_days=(), preferred_long_run_day=None, preferred_long_bike_day=None,
        strength_sessions_per_week=0, target_sessions_per_week=5,
        discipline_sessions_per_week={"running":2,"cycling":2,"swimming":1},
        availability_slots=tuple(x for x in ctx.preferences.availability_slots if x.weekday in (1,2,3,6))))
    windows = tuple(w.model_copy(update={"sports":tuple(s.model_copy(update={
        "longest_distance_m":Decimal("100000")}) for s in w.sports)}) for w in ctx.training.windows)
    request = ctx.request.model_copy(update=dict(preferences=prefs,horizon_end_date=ctx.goals[0].event_date))
    ctx = ctx.model_copy(update=dict(request=request, preferences=prefs,
        training=ctx.training.model_copy(update={"windows":windows}),
        performance=PerformanceSnapshot(cycling_ftp_watts=Decimal("250"),
            running_threshold_pace_seconds_per_km=Decimal("300"),
            swimming_css_seconds_per_100m=Decimal("100"))))
    return ctx.model_copy(update={"fingerprint":context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))})


@pytest.mark.parametrize("mode", ["classic", "v5", "optimized", "covered"])
def test_selection_roundtrip_and_atomic_accept(monkeypatch, mode):
    ctx, history = scenario()
    goal = ctx.goals[0].model_copy(update={"event_date":ctx.request.start_date + timedelta(days=34 if mode=='covered' else 19)})
    ctx = ctx.model_copy(update={"goals":(goal,)})
    if mode=="covered":
        ctx = complete_boundary_fixture(monkeypatch,ctx)
    engine, old, athlete, uid, source = seeded(compare_input(ctx)[0])

    def assemble(self, request, history_observer=None, **options):
        if history_observer:
            history_observer(history)
        return ctx
    monkeypatch.setattr(PlanningContextAssembler, "assemble", assemble)
    with Session(engine) as db:
        db.add(CompetitionGoal(id=goal.competition_goal_id, athlete_profile_id=athlete,
            created_by_user_id=uid, name="Test", timezone=goal.timezone_name, status="active",
            event_category=goal.category, event_format=goal.event_format, priority=goal.priority,
            event_date=goal.event_date, segments=[CompetitionGoalSegment(
                position=s.position, sport=s.sport, distance_m=s.distance_m) for s in goal.segments]))
        db.commit()
        app = PlanningPreviewApplication(db)
        args = dict(request=ctx.request, user_id=uid, choice=EngineChoice(mode="optimized" if mode=="covered" else mode, fixed_run=mode=="v5"))
        with pytest.raises(ValueError, match="ENGINE_NOT_AUTHORIZED"):
            app.generate(**args, settings=permissions(False))
        row = app.generate(**args, settings=permissions())
        db.expire_all()
        art = app.artifact(row)
        assert art.engine.effective == {"classic":"classic","covered":"optimized"}.get(mode,"v5"), art.engine.reasons
        if mode=="covered":
            assert len(art.engine.bricks)==2
            assert not eligibility(art.engine.comparison)
        if mode=="optimized":
            assert art.engine.comparison and art.engine.reasons and not art.engine.bricks
        if mode=="v5":
            assert all(x.prescription.date.weekday()==5 for x in art.sessions
                       if x.prescription.session_type.value=="RUN_LONG")
        from types import SimpleNamespace
        damaged = dict(row.artifact, engine=dict(row.artifact["engine"], baseline="0"*64))
        with pytest.raises(PlanningPreviewFingerprintMismatchError):
            app.artifact(SimpleNamespace(artifact=damaged,artifact_fingerprint=art.fingerprint,
                athlete_profile_id=athlete,algorithm_version=row.algorithm_version,
                configuration_version=row.configuration_version))
        accept = dict(preview_id=row.id, athlete_id=athlete, user_id=uid, role="athlete")
        with pytest.raises(PlanningPreviewFingerprintMismatchError):
            app.accept(**accept, settings=permissions())
        accept["expected_fingerprint"] = art.fingerprint
        with pytest.raises(PlanningConflictReviewChangedError):
            app.accept(**accept, settings=permissions(False))
        with pytest.raises(RuntimeError, match="injected_accept_failure"):
            app.accept(**accept, settings=permissions(), fail_after_sessions=1)
        assert db.scalar(select(TrainingPlan)) is None
        assert db.scalar(select(PlannedTrainingSession)) is None
        plan = app.accept(**accept, settings=permissions())
        assert plan.source_preview_id==row.id
        assert sorted((s.scheduled_date,s.sport,s.planned_duration_seconds)
                      for s in db.scalars(select(PlannedTrainingSession))) == sorted(
            (p.prescription.date,p.prescription.discipline,p.prescription.target_duration_minutes*60)
            for p in art.sessions if p.prescription.discipline!="competition")
        assert app.artifact(plan.source_preview).engine==art.engine
        from app.db.models import StructuredWorkout
        actual = db.execute(select(PlannedTrainingSession,StructuredWorkout).join(
            StructuredWorkout,StructuredWorkout.planned_training_session_id==PlannedTrainingSession.id)).all()
        assert sorted((s.scheduled_date,s.title,w.parsed_definition().model_dump_json())
                      for s,w in actual)==sorted(
            (p.prescription.date,p.prescription.session_type.value,p.workout.definition.model_dump_json())
            for p in art.sessions if p.workout.buildable)
        if mode=="covered":
            from app.api.v1.routes.planning_previews import _training_plan_response
            response = _training_plan_response(db,plan)
            assert response["preview_fingerprint"]==art.fingerprint
            assert sorted((s["brick"]["identity"],s["brick"]["order"],s["sport"],s["planned_duration_seconds"])
                          for s in response["sessions"] if "brick" in s)==sorted(
                (b.identity,p.order,p.sport,p.minutes*60) for b in art.engine.bricks for p in b.components)
