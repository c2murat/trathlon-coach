"""Pure minimum shadow contract; existing planners remain the source of policy."""
from datetime import date, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.domains.planning.unified_evaluation import (
    EvaluationDatum, IntentBuildSnapshot, BuiltIntentWorkout, assemble_week_evaluation,
)
from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.calendar_candidate_validation import validate_calendar_candidate
from app.domains.planning.calendar_search_diagnostics import CalendarSearchReport, capture_calendar_search
from app.domains.planning.intent_workouts import IntentWorkoutBuild
from app.domains.planning.preview import build_preview_artifact
from app.domains.planning.strength_timing_policy import build_strength_temporal_policy_shadow
from app.domains.planning.volume_intent import VolumeShadowBuild
from app.domains.planning.weekly_intent import build_session_plan_with_intent
from app.domains.planning.workout_builder import WorkoutBuilderConfig
from tests.test_weekly_intent_shadow import profile_context
from tests.test_structural_weekly_intent import inputs


@pytest.fixture(scope="module")
def sample():
    ctx = profile_context()
    season, budgets, cfg = inputs(ctx)
    content = IntentWorkoutBuild(ctx, WorkoutBuilderConfig(version="test", algorithm_version="test"))
    volume = VolumeShadowBuild(ctx, cfg)
    def prepare(intent, prescriptions):
        volume.prepare(intent, prescriptions)
        content.prepare(intent, prescriptions)
    with capture_calendar_search(boundary_context="GENERATED_CALENDAR_SNAPSHOT") as attempts:
        plan, shadow, structural = build_session_plan_with_intent(ctx, season, budgets, cfg,
            workout_observer=prepare, coherent_volume=True)
    drafts = content.finish(plan, structural)
    structural = content.annotate(structural)
    artifact = build_preview_artifact(athlete_id=ctx.request.athlete_id, timezone_name=ctx.request.timezone_name,
        context_fingerprint_value=ctx.fingerprint, season=season, budgets=budgets, session_plan=plan,
        goals=(), workout_drafts=drafts, algorithm_version="test", configuration_version="test", structural_planning=structural)
    return ctx, cfg, artifact, shadow, content, volume.finish(plan, shadow, drafts, artifact.load_reconciliation), CalendarSearchReport(
        athlete_id=artifact.athlete_id, context_fingerprint=ctx.fingerprint, plan_fingerprint=plan.fingerprint,
        final_training_sessions=sum(s.discipline != "competition" for w in plan.weeks for s in w.sessions),
        final_unplaced_sessions=sum(len(w.unplaced) for w in structural.weeks), attempts=tuple(attempts))


def evaluate(sample, **kwargs):
    return assemble_week_evaluation(sample[2], sample[2].session_plan.weeks[0].week_start,
        route="build_session_plan_with_intent/coherent_volume", **kwargs)


def quantities(report):
    return {q.name: q for q in report.quantities}


def inventory(sample, **updates):
    intent = sample[2].structural_planning.weeks[0].intent
    return IntentBuildSnapshot(athlete_id=intent.athlete_id, context_fingerprint=intent.context_fingerprint,
        week_start=intent.week_start, intent_snapshot=context_fingerprint(intent), complete=True,
        records=tuple(BuiltIntentWorkout(intent_id=s.intent_id, workout=sample[4].drafts[s.intent_id])
                      for s in intent.session_intents)).model_copy(update=updates)


def test_available_sources_referenced_without_recalculation(sample, monkeypatch):
    import app.domains.planning.prescribed_load as load
    import app.domains.planning.weekly_distribution as distribution
    def forbidden(*args, **kwargs):
        raise AssertionError("Assembler must consume evidence, not recompute it")
    monkeypatch.setattr(load, "estimate_prescribed_load", forbidden)
    monkeypatch.setattr(distribution, "distribute_week", forbidden)
    timing = build_strength_temporal_policy_shadow(sample[0], sample[2])
    r = evaluate(sample, intent_shadow=sample[3], volume=sample[5],
        volume_result_snapshot=context_fingerprint(sample[2].session_plan.weeks[0]),
        search=sample[6], strength_timing=timing, built=inventory(sample))
    assert {s.source for s in r.sources} >= {"weekly_intent", "volume", "load_reconciliation", "search_report", "strength_timing_shadow"}
    assert quantities(r)["intended_frequency"].value == 6
    assert quantities(r)["assigned_frequency"].value == 6
    assert quantities(r)["built_frequency"].value == 6
    assert len({s.intent_id for s in r.sessions}) == 6
    assert all(s.construction == "BUILT" and s.placement == "ASSIGNED" for s in r.sessions)
    assert not r.activation_authorized


def test_partial_sources_unknown_not_zero_and_observed_not_planned(sample):
    artifact = sample[2].model_copy(update={"structural_planning": None, "load_reconciliation": None})
    r = assemble_week_evaluation(artifact, artifact.session_plan.weeks[0].week_start, route="legacy-null")
    q = quantities(r)
    assert q["intended_frequency"].state == "UNKNOWN" and q["intended_frequency"].value is None
    assert q["assigned_frequency"].value == 6
    assert q["observed_load"].semantic == "OBSERVED" and q["observed_load"].state == "UNKNOWN"
    assert q["competition_duration"].state == "NOT_APPLICABLE"
    assert q["unassigned_frequency"].state == "UNKNOWN"


def test_zero_is_known_and_units_and_semantics_preserved(sample):
    q = quantities(evaluate(sample))
    assert q["unassigned_frequency"].value == 0 and q["unassigned_frequency"].state == "KNOWN"
    assert q["weekly_load_target"].semantic == "TARGET" and q["weekly_load_target"].unit == "load_units"
    assert q["assigned_duration"].semantic == "PRESCRIPTION" and q["assigned_duration"].unit == "minutes"
    assert q["estimated_load_known_subtotal"].semantic == "ESTIMATE"


@pytest.mark.parametrize("state,value", [("UNKNOWN", 0), ("KNOWN", None), ("NOT_APPLICABLE", 0)])
def test_invalid_value_states(state, value):
    with pytest.raises(ValidationError):
        EvaluationDatum(name="x", semantic="TARGET", unit="minutes", state=state, value=value, source=None, reason="x")


@pytest.mark.parametrize("field,value", [("athlete_id", UUID(int=99)), ("context_fingerprint", "other"), ("plan_fingerprint", "0"*64)])
def test_foreign_intent_report_rejected(sample, field, value):
    with pytest.raises(ValueError, match="SCOPE_MISMATCH"):
        evaluate(sample, intent_shadow=sample[3].model_copy(update={field: value}))


def test_wrong_week_rejected(sample):
    with pytest.raises(ValueError, match="WEEK_SCOPE"):
        assemble_week_evaluation(sample[2], sample[2].plan_end+timedelta(days=7), route="test")


@pytest.mark.parametrize("field,value", [("athlete_id", UUID(int=99)), ("context_fingerprint", "other"),
    ("week_start", date(1999, 1, 1)), ("intent_snapshot", "0"*64)])
def test_wrong_build_snapshot_rejected(sample, field, value):
    with pytest.raises(ValueError, match="BUILD_SNAPSHOT_SCOPE_MISMATCH"):
        evaluate(sample, built=inventory(sample, **{field:value}))


def test_duplicate_and_foreign_build_session_rejected(sample):
    b = inventory(sample)
    for records in ((b.records[0], b.records[0]), (b.records[0].model_copy(update={"intent_id":"foreign"}),)):
        with pytest.raises(ValueError, match="DUPLICATE_OR_FOREIGN"):
            evaluate(sample, built=b.model_copy(update={"records":records}))


def test_stale_comparison_rejected_even_with_unchanged_public_fingerprint(sample):
    shadow = sample[3]; first = shadow.weeks[0]
    cmp = first.comparison
    obs = cmp.actual_placement[0].model_copy(update={"date":cmp.actual_placement[0].date+timedelta(days=1)})
    bad = first.model_copy(update={"comparison":cmp.model_copy(update={"actual_placement":(obs,)+cmp.actual_placement[1:]})})
    with pytest.raises(ValueError, match="STALE_INTENT_COMPARISON"):
        evaluate(sample, intent_shadow=shadow.model_copy(update={"weeks":(bad,)+shadow.weeks[1:]}))


def test_partial_load_is_not_total_and_existing_comparisons_are_not_reinvented(sample):
    r = evaluate(sample)
    q = quantities(r); source = sample[2].load_reconciliation.weeks[0]
    assert q["estimated_load_known_subtotal"].value == source.known_subtotal
    if source.coverage != "COMPLETE":
        assert q["workout_estimated_load"].value is None
        assert q["workout_estimated_load"].coverage == source.coverage
    comparisons = {e.name:e for e in r.evaluations}
    assert comparisons["target_vs_assigned_load"].state == ("REFERENCED" if sample[2].session_plan.weeks[0].load_delta is not None else "NOT_EVALUABLE")
    assert comparisons["estimated_load_vs_budget"].state == ("REFERENCED" if source.within_tolerance is not None else "NOT_EVALUABLE")
    assert comparisons["assigned_vs_estimated_load"].state == "DEFERRED"


def test_incomplete_build_inventory_cannot_hide_assigned_workout(sample):
    with pytest.raises(ValueError, match="COMPLETE_BUILD_INVENTORY_OMITS"):
        evaluate(sample, built=inventory(sample, records=()))


def test_unassigned_built_and_not_built_require_explicit_build_evidence(sample):
    artifact = sample[2]; structural = artifact.structural_planning; result = structural.weeks[0]
    week = artifact.session_plan.weeks[0]; removed = week.sessions[-1]
    desired = next(s for s in result.intent.session_intents if (s.sport,s.role,s.target_duration_minutes,s.allocated_load)==
                   (removed.discipline,removed.session_type.value,removed.target_duration_minutes,removed.target_load))
    from app.domains.planning.weekly_intent import UnplacedSessionIntent
    reduced = week.model_copy(update={"sessions":week.sessions[:-1]})
    result = result.model_copy(update={"placed":result.placed-1,"placed_intent_ids":tuple(i for i in result.placed_intent_ids if i!=desired.intent_id),
        "unplaced":(UnplacedSessionIntent(session=desired, reason="SYNTHETIC_CAPACITY"),)})
    artifact = artifact.model_copy(update={"load_reconciliation":None,
        "session_plan":artifact.session_plan.model_copy(update={"weeks":(reduced,)+artifact.session_plan.weeks[1:]}),
        "structural_planning":structural.model_copy(update={"weeks":(result,)+structural.weeks[1:]}),
        "sessions":artifact.sessions[:len(week.sessions)-1]+artifact.sessions[len(week.sessions):]})
    def row(build):
        r = assemble_week_evaluation(artifact, week.week_start, route="synthetic", built=build)
        return next(s for s in r.sessions if s.intent_id==desired.intent_id)
    b = inventory(sample)
    assert row(None).construction == "UNKNOWN"
    assert row(b).construction == "BUILT" and row(b).placement == "UNASSIGNED"
    assert row(b.model_copy(update={"records":tuple(s for s in b.records if s.intent_id!=desired.intent_id)})).construction == "NOT_BUILT"


@pytest.mark.parametrize("role", ["EXPERIMENTAL_REFERENCE", "EXPERIMENTAL_CANDIDATE"])
def test_calendar_identity_coverage_fallback_and_no_baseline_load_leak(sample, role):
    w = sample[2].session_plan.weeks[0]
    c = validate_calendar_candidate(w,w,sample[0],sample[1])
    r = evaluate(sample, calendar=role, candidate=w if role.endswith("CANDIDATE") else None, calendar_validation=c)
    assert r.identity.calendar == role
    assert any(e.name=="calendar_candidate" and e.state=="REFERENCED" for e in r.evaluations)
    assert c.fallback_required and not c.activation_authorized
    if role.endswith("CANDIDATE"):
        assert quantities(r)["workout_estimated_load"].value is None
        assert all(s.workout is None for s in r.sessions)


@pytest.mark.parametrize("damage", ["role", "candidate_hash", "athlete", "reference_hash"])
def test_wrong_calendar_binding_rejected(sample, damage):
    w = sample[2].session_plan.weeks[0]; c = validate_calendar_candidate(w,w,sample[0],sample[1])
    if damage=="role":
        with pytest.raises(ValueError, match="IS_NOT_EFFECTIVE"):
            evaluate(sample, calendar_validation=c)
        return
    field = {"candidate_hash":"candidate_fingerprint","reference_hash":"reference_fingerprint","athlete":"athlete_id"}[damage]
    c = c.model_copy(update={field:UUID(int=99) if damage=="athlete" else "0"*64})
    with pytest.raises(ValueError, match="CALENDAR_EVALUATION_BINDING"):
        evaluate(sample, calendar="EXPERIMENTAL_CANDIDATE", candidate=w, calendar_validation=c)


def test_determinism_including_serialization_and_nested_input_mutation(sample):
    before = sample[2].model_dump_json()
    a = evaluate(sample, intent_shadow=sample[3]); b = evaluate(sample, intent_shadow=sample[3])
    assert a.model_dump_json() == b.model_dump_json()
    assert sample[2].model_dump_json() == before
    with pytest.raises(ValidationError):
        a.identity.route = "changed"
    # References and scalars retain no aliases to mutable placement dictionaries.
    snapshot = a.model_dump_json()
    from copy import deepcopy
    artifact = deepcopy(sample[2]); r = assemble_week_evaluation(artifact, artifact.plan_start, route="synthetic")
    old = r.model_dump_json(); artifact.sessions[0].prescription.placement.context["new"] = True
    assert r.model_dump_json() == old and a.model_dump_json() == snapshot


def test_strength_partial_does_not_change_effective_duration(sample):
    policy = build_strength_temporal_policy_shadow(sample[0],sample[2])
    before = sample[2].model_dump_json()
    r = evaluate(sample,strength_timing=policy)
    assert all(e.estimate.coverage == "partial" for e in policy.evaluations)
    assert "STRENGTH_EFFECTIVE_DURATION_REMAINS_LEGACY" in r.limitations
    assert before == sample[2].model_dump_json()


def test_no_production_consumer_or_new_decisions():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]/"app"
    # 7.2-7.4 are explicitly authorized pure shadow consumers, not production paths.
    shadow = {"unified_evaluation.py", "intent_outcome.py", "load_outcome.py", "unified_diagnostics.py"}
    # 8.2 authorizes only this request-scoped observational adapter, never decisions.
    observation = root/"application"/"preview_evaluation.py"
    assert not [p for p in root.rglob("*.py") if p!=observation and p.name not in shadow and "unified_evaluation" in p.read_text(encoding="utf-8")]
    assert not [p for p in root.rglob("*.py") if p!=observation and p.name not in {"intent_outcome.py", "load_outcome.py", "unified_diagnostics.py"} and "intent_outcome" in p.read_text(encoding="utf-8")]
    assert not [p for p in root.rglob("*.py") if p!=observation and p.name not in {"load_outcome.py", "unified_diagnostics.py"} and "load_outcome" in p.read_text(encoding="utf-8")]
    assert not [p for p in root.rglob("*.py") if p!=observation and p.name!="unified_diagnostics.py" and "unified_diagnostics" in p.read_text(encoding="utf-8")]


def test_ambiguous_intent_links_are_not_counted_twice(sample):
    r = evaluate(sample)
    assert "AMBIGUOUS_ROLE_MATCH_NO_PERSISTENT_INTENT_ID_ON_WORKOUT" in r.limitations
    assert quantities(r)["assigned_frequency"].value == 6
    assert quantities(r)["built_frequency"].state == "UNKNOWN"
    assert len({s.result_index for s in r.sessions if s.result_index is not None}) == 6
    assert len({s.reference for s in r.sessions}) == len(r.sessions)


def test_volume_requires_current_result_binding(sample):
    with pytest.raises(ValueError, match="VOLUME_REQUIRES_EXPLICIT_RESULT"):
        evaluate(sample, volume=sample[5], volume_result_snapshot="0"*64)


def test_final_workout_context_checked_even_if_intent_identity_is_ambiguous(sample):
    artifact = sample[2]; p = artifact.sessions[0]
    bad = p.model_copy(update={"workout":p.workout.model_copy(update={"context_fingerprint":"foreign"})})
    with pytest.raises(ValueError, match="FINAL_WORKOUT_SCOPE"):
        assemble_week_evaluation(artifact.model_copy(update={"sessions":(bad,)+artifact.sessions[1:]}),artifact.plan_start,route="test")


def test_stale_load_row_cannot_mix_weeks(sample):
    artifact = sample[2]; load = artifact.load_reconciliation; w = load.weeks[0]
    s = w.sessions[0].model_copy(update={"date":w.sessions[0].date+timedelta(days=1)})
    bad = w.model_copy(update={"sessions":(s,)+w.sessions[1:]})
    artifact = artifact.model_copy(update={"load_reconciliation":load.model_copy(update={"weeks":(bad,)+load.weeks[1:]})})
    with pytest.raises(ValueError, match="STALE_LOAD"):
        assemble_week_evaluation(artifact,artifact.plan_start,route="test")


def test_source_revision_changes_identity_without_changing_public_fingerprint(sample):
    artifact = sample[2]
    changed = artifact.model_copy(update={"load_reconciliation":None})
    a = evaluate(sample)
    b = assemble_week_evaluation(changed,changed.plan_start,route=a.identity.route)
    assert a.identity.artifact_fingerprint == b.identity.artifact_fingerprint
    assert a.identity.artifact_snapshot != b.identity.artifact_snapshot
    assert a.fingerprint != b.fingerprint


def test_duplicate_intent_ids_rejected(sample):
    artifact = sample[2]; structural = artifact.structural_planning; w = structural.weeks[0]
    intent = w.intent.model_copy(update={"session_intents":(w.intent.session_intents[0],)*len(w.intent.session_intents)})
    bad = structural.model_copy(update={"weeks":(w.model_copy(update={"intent":intent}),)+structural.weeks[1:]})
    with pytest.raises(ValueError, match="DUPLICATE_SESSION_INTENT"):
        assemble_week_evaluation(artifact.model_copy(update={"structural_planning":bad}),artifact.plan_start,route="test")


def test_bad_strength_binding_rejected(sample):
    policy = build_strength_temporal_policy_shadow(sample[0],sample[2])
    with pytest.raises(ValueError, match="STRENGTH_ARTIFACT"):
        evaluate(sample,strength_timing=policy.model_copy(update={"artifact_fingerprint":"0"*64}))


def test_route_and_calendar_are_part_of_identity(sample):
    a = evaluate(sample)
    b = assemble_week_evaluation(sample[2],sample[2].plan_start,route="other_entry_point")
    assert a.fingerprint != b.fingerprint
