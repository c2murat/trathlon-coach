"""Only synthetic sessions and isolated SQLite data."""
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.application.preview_evaluation import observe_preview, capture_preview_evidence
from app.core.settings import Settings, get_settings
from app.domains.planning.load_calibration import History, Pair, fit, review
from app.domains.planning.prescribed_load import PrescribedLoadEstimate
from tests.test_preview_evaluation import configured

DAY = date(2026, 12, 21)


def history():
    rows = []
    for age in (210,203,196,189,182,175,70,63,56,49,42,35):
        d = DAY - timedelta(days=age)
        rows.append(Pair(day=d, available=d, sport="cycling", seconds=3600, actual_seconds=5400,
            estimate=100, observed=165, method="cycling_power", observed_method="cycling_power",
            quality="MEDIUM", observed_quality="high", eligible=True))
    return History(athlete_id=uuid4(), cutoff=DAY, planned={"cycling":12}, pairs=tuple(rows), exclusions={})


def test_future_holdout_does_not_fit_or_rescale_duration():
    h = history()
    model = fit(h,"cycling")
    assert model.factor == Decimal("1.1")
    assert model.training == model.validation == 6
    assert (model.original_error,model.adjusted_error) == (15,0)
    changed = h.model_copy(update={"pairs":tuple(p.model_copy(update={"observed":180})
        if p.day >= DAY-timedelta(days=90) else p for p in h.pairs)})
    assert fit(changed,"cycling").factor == model.factor
    assert fit(changed,"cycling").adjusted_error == 15
    assert fit(h,"strength").factor is None
    assert fit(h,"running").factor is None


@pytest.mark.parametrize("change", [
    {"available":DAY}, {"day":DAY}, {"observed_method":"heart_rate"}, {"quality":"LOW"},
    {"eligible":False}, {"observed":0}, {"actual_seconds":0}, {"available":DAY-timedelta(days=40)},
])
def test_suppresses_missing_invalid_late_or_indirect(change):
    h = history()
    rows = (h.pairs[0].model_copy(update=change), *h.pairs[1:])
    assert fit(h.model_copy(update={"pairs":rows}),"cycling").factor is None


def test_rejects_selection_instability_and_failed_holdout():
    h = history()
    assert fit(h.model_copy(update={"planned":{"cycling":13}}),"cycling").factor is None
    for indices in ([0,1,2], [11]):
        rows = tuple(p.model_copy(update={"observed":135}) if i in indices else p for i,p in enumerate(h.pairs))
        assert fit(h.model_copy(update={"pairs":rows}),"cycling").factor is None


def test_preserves_quality_and_separates_competition_and_workout_views():
    h = history()
    estimate = PrescribedLoadEstimate(value=100, known_subtotal=100, methods=("cycling_power",),
        quality="MEDIUM", coverage="COMPLETE", known_duration_seconds=3600,
        estimated_duration_seconds=0, unknown_steps=0, warnings=())
    session = SimpleNamespace(sport="cycling",prescribed_load_estimate=estimate)
    week = SimpleNamespace(sessions=[session],coverage="COMPLETE",competition_sessions=1,prescribed_estimated_total=Decimal(100))
    loads = {(s,n):Decimal(v) for s,n,v in [
        ("week","estimated_constructed",140),("week","estimated_built_unassigned",40),
        ("cycling","budget",50),("cycling","assigned",45)]}
    r = review(h,week,loads,{})
    assert (r.competitions,r.constructed,r.built_unassigned,r.calibrated)==(1,140,40,110)
    sport = r.sports[0]
    assert (sport.original,sport.difference,sport.quality,sport.coverage)==(100,10,"MEDIUM","COMPLETE")
    assert (sport.duration_effect,sport.rate_effect)==(50,15)
    assert (sport.allocation_gap,sport.prescription_gap)==(-5,55)
    session.prescribed_load_estimate=estimate.model_copy(update={"quality":"LOW","coverage":"PARTIAL"})
    assert review(h,week,loads,{}).calibrated is None
    week.sessions=[]
    assert review(h,week,loads,{}).calibrated is None


def test_flag_is_independent_and_week_only_without_mutation():
    client,db,pid,artifact = configured()
    url=f"/planning/previews/{pid}"
    params={"week_start":artifact.plan_start.isoformat()}
    try:
        before=client.get(url).json()
        old=client.get(url+"/evaluation",params=params).json()
        assert "calibration" not in old["week"]
        client.app.dependency_overrides[get_settings]=lambda:Settings(_env_file=None,
            planning_evaluation_enabled=True,load_calibration_enabled=True,hybrid_volume_enabled=False)
        new=client.get(url+"/evaluation",params=params).json()
        extra=new["week"].pop("calibration")
        assert extra["calibrated"] is None and extra["version"]=="LOAD_CALIBRATION_SHADOW_V1"
        assert old==new
        assert client.get(url).json()==before
        assert not db.new and not db.dirty
    finally:
        db.close()


def test_v5_bound_unplaced_and_scope():
    from tests.test_season_continuity import season_case
    from tests.test_hybrid_volume import compare_input,scenario
    ctx=season_case("A")
    art,shadow,drafts=compare_input(ctx,scenario()[1],recovery=True)
    evidence=capture_preview_evidence(art,shadow,drafts)
    start=next(w.intent.week_start for w in art.structural_planning.weeks if w.unplaced)
    h=History(athlete_id=art.athlete_id,cutoff=art.plan_start,planned={},pairs=(),exclusions={})
    digest=art.model_dump_json()
    result=observe_preview(art,start,evidence=evidence,calibration_history=h)["week"]
    r=result["calibration"]
    assert r["calibrated"] is None
    assert r["built_unassigned"] is None and r["constructed"] is None
    assert Decimal(r["unassigned_partial"]) > 0
    assert Decimal(r["constructed_partial"]) > Decimal(r["unassigned_partial"])
    assert art.model_dump_json()==digest
    with pytest.raises(ValueError,match="CALIBRATION_SCOPE"):
        observe_preview(art,start,evidence=evidence,calibration_history=h.model_copy(update={"athlete_id":uuid4()}))


@pytest.mark.parametrize("conflict", ["parent", "duplicate", "late", "automatic"])
def test_scoped_verified_links_and_multisport_exclusion(conflict):
    from zoneinfo import ZoneInfo
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from app.application.load_calibration import read_history
    from app.db.base import Base
    from app.db.models import (AthleteProfile, CompletedActivity, ActivityTrainingLoad,
                               PlannedSessionActivityLink)
    from tests.test_execution_evidence import add_session, workout

    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        athlete = AthleteProfile(display_name="Fixture",timezone="UTC",unit_system="metric")
        db.add(athlete)
        db.flush()
        day = date.today()+timedelta(days=5)
        add_session(db, athlete, day=day, definition=workout())
        source=db.scalar(select(CompletedActivity))
        link=db.scalar(select(PlannedSessionActivityLink))
        load=ActivityTrainingLoad(completed_activity_id=source.id, load_value=64, method="heart_rate",
            quality="medium", duration_seconds=2700, algorithm_version="0.7b.1", unit="load_points",
            calculated_at=source.start_at+timedelta(hours=1), coverage="complete")
        db.add(load)
        db.flush()
        def collect():
            return read_history(db, athlete.id, day+timedelta(days=1), ZoneInfo("UTC"))
        assert len(collect().pairs)==1 and not collect().pairs[0].eligible
        if conflict=="parent":
            db.add(CompletedActivity(athlete_id=athlete.id, source_summary="manual", sport="multisport",
                name="Parent", start_at=source.start_at, timezone="UTC", elapsed_time_s=7200))
        elif conflict=="duplicate":
            other=add_session(db,athlete,day=day,with_activity=False)
            db.add(PlannedSessionActivityLink(athlete_profile_id=athlete.id,planned_training_session_id=other.id,
                completed_activity_id=source.id,match_source="manual",match_confidence="high"))
        elif conflict=="automatic":
            link.match_source="automatic"
            link.algorithm_version="test"
        else:
            load.calculated_at=source.start_at+timedelta(days=2)
        db.flush()
        assert not collect().pairs
    engine.dispose()
