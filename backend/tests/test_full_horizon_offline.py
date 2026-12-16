"""New guarantees for the offline comparator; sports rules remain existing ones."""
from datetime import timedelta
from uuid import UUID
import pytest

from scripts.audit_full_horizon import compare_horizon, week_features, summarize_samples, phase_loads
from app.domains.planning.calendar_candidate_validation import validate_calendar_candidate
from app.domains.planning.calendar_coordination import generated_boundaries
from tests.test_unified_evaluation import sample
from tests.test_compatible_double_sessions import pair_week


def compare(sample, *, candidate=None, reports=None, context=None, reference=None):
    ctx,cfg,artifact=sample[:3];ctx=context or ctx;before=reference or artifact.session_plan.weeks;after=candidate or before
    rows=reports or tuple(validate_calendar_candidate(a,b,ctx,cfg,boundaries=generated_boundaries(a,after,ctx)) for a,b in zip(before,after))
    return compare_horizon(artifact,ctx,before,after,before,rows,cfg)


def test_complete_horizon_and_phase_projection_deterministic(sample):
    before=[x.model_dump_json() for x in sample[:3] if hasattr(x,"model_dump_json")]
    result=compare(sample)
    assert result==compare(sample)
    assert len(result["weeks"])==len(sample[2].session_plan.weeks)
    assert sum(p["weeks"] for p in result["phases"].values())==len(result["weeks"])
    totals=phase_loads(result["weeks"])
    assert all(v["reference_assigned"]==v["proposal_assigned"] for v in totals.values())
    assert all(v["reference_estimated"] is None and v["proposal_estimated"] is None for v in totals.values())
    assert result["changed_weeks"]==0 and not result["activation_authorized"]
    assert before==[x.model_dump_json() for x in sample[:3] if hasattr(x,"model_dump_json")]
    # A sorted date vector alone cannot detect two different sessions exchanging days.
    weeks=sample[2].session_plan.weeks;w=weeks[0];sessions=list(w.sessions)
    i,j=next((i,j) for i,a in enumerate(sessions) for j,b in enumerate(sessions) if i<j and a.date!=b.date and a.flexible and b.flexible)
    a,b=sessions[i],sessions[j];sessions[i]=a.model_copy(update={"date":b.date});sessions[j]=b.model_copy(update={"date":a.date})
    changed=w.model_copy(update={"sessions":tuple(sorted(sessions,key=lambda s:s.date))})
    assert sorted(s.date for s in changed.sessions)==sorted(s.date for s in w.sessions)
    assert compare(sample,candidate=(changed,)+weeks[1:])["changed_weeks"]==1


def test_foreign_athlete_rejected(sample):
    ctx=sample[0].model_copy(update={"request":sample[0].request.model_copy(update={"athlete_id":UUID(int=87)})})
    with pytest.raises(ValueError,match="CONTEXT_MISMATCH"):compare(sample,context=ctx)


def test_horizon_cannot_be_truncated(sample):
    with pytest.raises(ValueError,match="LENGTH_MISMATCH"):compare(sample,candidate=sample[2].session_plan.weeks[:-1])


def test_stale_candidate_receipt_rejected(sample):
    weeks=sample[2].session_plan.weeks
    rows=tuple(validate_calendar_candidate(w,w,sample[0],sample[1],boundaries=generated_boundaries(w,weeks,sample[0])) for w in weeks)
    rows=(rows[0].model_copy(update={"candidate_fingerprint":"0"*64}),)+rows[1:]
    with pytest.raises(ValueError,match="STALE_WEEK_VALIDATION"):compare(sample,reports=rows)


def test_foreign_week_receipt_rejected(sample):
    weeks=sample[2].session_plan.weeks
    rows=tuple(validate_calendar_candidate(w,w,sample[0],sample[1],boundaries=generated_boundaries(w,weeks,sample[0])) for w in weeks)
    rows=(rows[0].model_copy(update={"context_fingerprint":"f"*64}),)+rows[1:]
    with pytest.raises(ValueError,match="FOREIGN_WEEK_VALIDATION"):compare(sample,reports=rows)


def test_content_change_is_not_calendar_improvement(sample):
    weeks=sample[2].session_plan.weeks;w=weeks[0]
    changed=w.model_copy(update={"sessions":(w.sessions[0].model_copy(update={"target_duration_minutes":999}),)+w.sessions[1:]})
    with pytest.raises(ValueError,match="SESSION_CONTENT"):compare(sample,candidate=(changed,)+weeks[1:])


def test_inside_boundaries_known_outside_not_assumed_empty(sample):
    weeks=sample[2].session_plan.weeks;ctx=sample[0]
    assert generated_boundaries(weeks[1],weeks,ctx)[0].coverage=="KNOWN_SESSIONS"
    assert generated_boundaries(weeks[-1],weeks,ctx)[1].coverage=="UNKNOWN"
    assert generated_boundaries(weeks[0],weeks,ctx)[0].coverage in {"PARTIAL","UNKNOWN"}


@pytest.mark.parametrize("sports,category,legs",[
    (("swimming","strength"),"triathlon",("swim","bike","run")),
    (("cycling","running"),"duathlon",("run","bike","run")),
    (("swimming","running"),"aquathlon",("swim","run")),
])
def test_double_projection_preserves_two_occurrences_not_a_brick(sports,category,legs):
    ctx,w,cfg=pair_week(sports,category,legs,days=(1,))
    row=week_features(w,ctx,cfg)
    assert row["training"]==2 and row["double_days"]==1 and row["explicit_bricks"]==0
    assert row["minutes"]==60 and next(d for d in row["days"] if d["sessions"])["compatible_pairs"]


def test_unknown_duration_not_zero(sample):
    w=sample[2].session_plan.weeks[0]
    w=w.model_copy(update={"sessions":tuple(s.model_copy(update={"target_duration_minutes":None}) for s in w.sessions)})
    assert week_features(w,*sample[:2])["minutes"] is None


def test_measurement_percentiles_only_with_enough_samples():
    rows=[dict(seconds=float(i),exclusive_seconds=float(i),rss_before=None,rss_after=None) for i in range(1,21)]
    assert summarize_samples(rows[:2])["p95_descriptive_seconds"] is None
    assert summarize_samples(rows)["p95_descriptive_seconds"]==19


def test_auditor_is_not_imported_by_productive_code():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/"app"
    assert not any("audit_full_horizon" in p.read_text(encoding="utf-8") for p in root.rglob("*.py"))
