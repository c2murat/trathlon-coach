"""Synthetic-only whole horizon comparison. Run from backend with python -m scripts.compare_hybrid_volume."""
from collections import Counter
import json
from time import perf_counter

from tests.test_hybrid_volume import compare_input, scenario


def describe(nodes, factor=1):
    for node in nodes:
        if node.kind == "repeat":
            yield from describe(node.steps, factor * node.repetitions)
        else:
            d = node.duration
            seconds = (d.seconds if d.mode == "time" else d.estimated_seconds) if d else None
            yield dict(phase=node.phase, repeats=factor, seconds=seconds,
                       meters=d.meters if d else None,
                       target=node.target.model_dump(mode="json", exclude_none=True) if node.target else None)


def measure(ctx, rows, *, multi=False, continuity=False, progressive=False):
    started = perf_counter()
    artifact, shadow, _ = compare_input(ctx, rows, multi=multi, continuity=continuity, progressive=progressive)
    elapsed = perf_counter() - started
    weeks = []
    for week, review, load, structure in zip(artifact.session_plan.weeks, shadow.weeks,
            artifact.load_reconciliation.weeks, artifact.structural_planning.weeks, strict=True):
        sessions = []
        totals = Counter()
        for pair in artifact.sessions:
            s = pair.prescription
            if s.weekly_budget_start != week.week_start or s.discipline == "competition":
                continue
            totals[s.discipline] += s.target_duration_minutes
            nodes = list(describe(pair.workout.definition.steps)) if pair.workout.definition else []
            work = [n for n in nodes if n["phase"] == "work"]
            sessions.append(dict(day=s.date, sport=s.discipline, role=s.session_type.value,
                minutes=s.target_duration_minutes, intensity=s.intensity.value, quota=s.target_load,
                work_seconds=sum(n["seconds"]*n["repeats"] for n in work)
                    if work and all(n["seconds"] is not None for n in work) else None, steps=nodes))
        weeks.append(dict(start=week.week_start, phase=review.intent.phase, volume=totals,
            expected=Counter(s.sport for s in review.intent.session_intents),
            assigned=Counter(s["sport"] for s in sessions),
            minutes=sum(totals.values()), sessions=sessions, budget=load.weekly_load_budget,
            allocated=load.allocated_total, estimated=load.prescribed_estimated_total,
            quality=load.quality, coverage=load.coverage, unplaced=len(structure.unplaced),
            estimates=[dict(sport=s.sport, role=s.session_type, value=s.prescribed_load_estimate.value,
                            methods=s.prescribed_load_estimate.methods, coverage=s.prescribed_load_estimate.coverage)
                       for s in load.sessions],
            warnings=[w.code for w in week.warnings],
            decisions=[{v.name:v.value for v in d.inputs} for s in review.intent.session_intents
                       for d in s.progression.decisions if d.code in {"HYBRID_VOLUME_V1", "HYBRID_VOLUME_V2", "HYBRID_VOLUME_V3", "HYBRID_VOLUME_V4"}]))
    return dict(seconds=elapsed, weeks=weeks)


def main():
    cases = {}
    for count, day in ((8, 5), (9, 5), (9, 4)):
        ctx, history = scenario(count, day)
        before, after = measure(ctx, None), measure(ctx, history)
        for a, b in zip(before["weeks"], after["weeks"], strict=True):
            assert (a["start"], a["budget"], a["phase"]) == (b["start"], b["budget"], b["phase"])
        cases[f"{count}-{day}"] = dict(reference=before, hybrid=after, multi=measure(ctx, history, multi=True), continuity=measure(ctx, history, continuity=True),
            progressive=measure(ctx, history, progressive=True))
    print(json.dumps(cases, default=str))


if __name__ == "__main__":
    main()
