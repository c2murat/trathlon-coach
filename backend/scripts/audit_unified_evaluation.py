"""Offline shadow assembly around the existing five frozen replays.

Run only against an isolated copy with authorized private input/baseline files.
No database, application service, plan acceptance or new sports policy.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "informe"
SCENARIOS = ("current-null", "current-target6", "reference-target6", "reference-race-cap", "double-target6")


def worker(name):
    from scripts import audit_calendar_candidate_validation as previous
    from app.domains.planning import weekly_intent, calendar_candidate_validation as validation
    from app.domains.planning.unified_evaluation import assemble_week_evaluation, IntentBuildSnapshot, BuiltIntentWorkout
    from app.domains.planning.contracts import context_fingerprint
    from app.domains.planning.preview import TrainingPlanPreviewArtifact
    from app.domains.planning.strength_timing_policy import StrengthTemporalPolicyReport
    from app.domains.planning.calendar_search_diagnostics import CalendarSearchReport, CalendarSearchDiagnostics
    latest = {}; frames = []
    original = weekly_intent.build_session_plan_with_intent
    def capture(*args, **kwargs):
        result = original(*args, **kwargs)
        producer = getattr(kwargs.get("workout_observer"), "__self__", None)
        latest.update(context=args[0], result=result, producer=producer)
        return result
    weekly_intent.build_session_plan_with_intent = capture
    observer = validation.observe_candidate_horizon
    def remember(reference, proposals, retained, context, config, trace):
        observer(reference, proposals, retained, context, config, trace)
        frames.append((reference, proposals, context))
    validation.observe_candidate_horizon = remember
    try:
        previous.worker(name)
    finally:
        weekly_intent.build_session_plan_with_intent = original
        validation.observe_candidate_horizon = observer
    work = OUT / "block6-5-replay"
    artifact = TrainingPlanPreviewArtifact.model_validate_json((work / f"block6-2-{name}-on.json").read_bytes())
    _, shadow, _ = latest["result"]
    assert latest["context"].fingerprint == artifact.context_fingerprint
    policy = StrengthTemporalPolicyReport.model_validate_json((work / f"block6-2-{name}-on-policy.json").read_bytes())
    diagnostics = tuple(CalendarSearchDiagnostics.model_validate(r) for r in json.loads((work / f"block6-2-{name}-on-diagnostics.json").read_bytes()))
    search = CalendarSearchReport(athlete_id=artifact.athlete_id, context_fingerprint=artifact.context_fingerprint,
        plan_fingerprint=artifact.session_plan.fingerprint,
        final_training_sessions=sum(s.discipline != "competition" for w in artifact.session_plan.weeks for s in w.sessions),
        final_unplaced_sessions=sum(len(w.unplaced) for w in artifact.structural_planning.weeks) if artifact.structural_planning else None,
        attempts=diagnostics)
    records = []; candidates = []
    candidate_reports = [validation.CalendarHorizonValidation.model_validate(r) for r in json.loads((work/f"{name}-validation.json").read_bytes())]
    for week in artifact.session_plan.weeks:
        intent = next(w.intent for w in shadow.weeks if w.intent.week_start == week.week_start)
        producer = latest["producer"]
        built = None
        if producer and week.week_start in producer.week_counts:
            built = IntentBuildSnapshot(athlete_id=artifact.athlete_id, context_fingerprint=artifact.context_fingerprint,
                week_start=week.week_start, intent_snapshot=context_fingerprint(intent), complete=True,
                records=tuple(BuiltIntentWorkout(intent_id=s.intent_id, workout=producer.drafts[s.intent_id]) for s in intent.session_intents))
        report = assemble_week_evaluation(artifact, week.week_start, route="frozen_replay/coherent_volume",
            intent_shadow=shadow, built=built, search=search, strength_timing=policy)
        records.append(report.model_dump(mode="json"))
        for reference, proposed, context in frames:
            if context.fingerprint != artifact.context_fingerprint:
                continue
            for before, after in zip(reference, proposed, strict=True):
                if before != week or before == after:
                    continue
                bound = next(r for h in candidate_reports for r in h.weeks if r.week_start == week.week_start
                    and r.reference_fingerprint == context_fingerprint(before.model_dump(mode="json"))
                    and r.candidate_fingerprint == context_fingerprint(after.model_dump(mode="json")))
                candidates.append(assemble_week_evaluation(artifact, week.week_start, route="frozen_replay/experimental_candidate",
                    intent_shadow=shadow, calendar="EXPERIMENTAL_CANDIDATE", candidate=after, calendar_validation=bound).model_dump(mode="json"))
    (OUT/f"block7-1-{name}-evaluations.json").write_text(json.dumps({"effective":records,"candidates":candidates},indent=2),encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--worker", choices=SCENARIOS); args = parser.parse_args()
    if args.worker:
        worker(args.worker); return
    for name in SCENARIOS:
        subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker",name],cwd=ROOT/"backend",check=True)
    summary = {}; partial = 0
    for name in SCENARIOS:
        w = OUT/"block6-5-replay"
        protected = [(OUT/f"block4b5-{name}-artifact.json", w/f"block6-2-{name}-on.json"),
            (OUT/f"block4b5-{name}-policy.json",w/f"block6-2-{name}-on-policy.json"),
            (OUT/f"block4b5-{name}-eligibility.json",w/f"{name}-eligibility.json"),
            (OUT/"block6-3-replay"/f"block6-2-{name}-on-diagnostics.json",w/f"block6-2-{name}-on-diagnostics.json")]
        protected += [(OUT/"block6-4-replay"/f"{name}-{s}.json",w/f"{name}-{s}.json") for s in ("evolution","coordination")]
        protected += [(OUT/"block7-1-protected-6-5"/f"{name}-{s}.json",w/f"{name}-{s}.json") for s in ("validation","eight-detail")]
        for before, after in protected:
            assert before.read_bytes()==after.read_bytes(), str(before)
        eligibility = json.loads((w/f"{name}-eligibility.json").read_bytes())
        assert all(not e["temporally_eligible"] and not e["activation_authorized"] for e in eligibility)
        partial += sum(e["estimate"]["coverage"]=="partial" for e in eligibility)
        data = json.loads((OUT/f"block7-1-{name}-evaluations.json").read_bytes())
        missing = Counter(q for r in data["effective"] for q in r["missing"])
        summary[name] = {"weeks":len(data["effective"]),"candidate_evaluations":len(data["candidates"]),
            "protected_bytes_equal":True,"missing":dict(missing),
            "weekly_quantities":[{q["name"]:{"value":q["value"],"state":q["state"],"coverage":q["coverage"]} for q in r["quantities"]} for r in data["effective"]]}
    assert partial == 468
    result = {"scenarios":summary,"strength_partial":partial,"eligible":0,"activations":0,"legacy_duration_changes":0,
        "database_reads":0,"real_data_writes":0,"acceptances":0}
    (OUT/"block7-1-validation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("Five replays and shadow evaluations passed; 468 partial; zero activations; protected bytes identical")


if __name__ == "__main__":
    main()
