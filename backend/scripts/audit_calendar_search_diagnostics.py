"""Offline 6.2 identity replay and external performance measurements.

Frozen athlete inputs remain local. No database reads, real previews or accepts.
Wall-clock/memory observations never enter deterministic search diagnostics.
"""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "informe"
SCENARIOS = ("current-null", "current-target6", "reference-target6", "reference-race-cap", "double-target6")


def worker(name, enabled):
    from scripts import audit_structural_intent as replay
    from app.domains.planning import weekly_intent
    from app.domains.planning.calendar_search_diagnostics import capture_calendar_search
    original = weekly_intent.build_session_plan_with_intent
    latest = {}
    def active(ctx, season, budgets, config, *, workout_observer=None):
        if enabled:
            with capture_calendar_search(boundary_context="GENERATED_CALENDAR_SNAPSHOT") as records:
                result = original(ctx, season, budgets, config, workout_observer=workout_observer, coherent_volume=True)
            latest.update(context=ctx, diagnostics=tuple(records))
        else:
            result = original(ctx, season, budgets, config, workout_observer=workout_observer, coherent_volume=True)
            latest.update(context=ctx, diagnostics=())
        return result
    weekly_intent.build_session_plan_with_intent = active
    source = OUT / ("block4b2-double-input.json" if name == "double-target6" else f"block4a-{name}-input.json")
    mode = "on" if enabled else "off"
    dest = OUT / f"block6-2-{name}-{mode}.json"
    replay.worker(source, dest, False)
    from app.domains.planning.preview import TrainingPlanPreviewArtifact
    from app.domains.planning.strength_timing_policy import build_strength_temporal_policy_shadow
    artifact = TrainingPlanPreviewArtifact.model_validate_json(dest.read_text(encoding="utf-8"))
    report = build_strength_temporal_policy_shadow(latest["context"], artifact)
    policy_path = OUT / f"block6-2-{name}-{mode}-policy.json"
    policy_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    policy_bytes = policy_path.read_bytes()
    assert policy_bytes == (OUT / f"block4b5-{name}-policy.json").read_bytes()
    (OUT / f"block6-2-{name}-{mode}-diagnostics.json").write_text(
        json.dumps([d.model_dump(mode="json") for d in latest["diagnostics"]], indent=2), encoding="utf-8")


def performance():
    from app.domains.planning.weekly_distribution import distribute_week
    from app.domains.planning.calendar_search_diagnostics import capture_calendar_search
    from tests.test_compatible_double_sessions import shared_tri_plan
    from tests.test_frequency_intent import tri
    ctx = tri(6)
    plan, _, _, config = shared_tri_plan()
    week = plan.weeks[0]
    source = OUT / "block6-2-baseline/backend__app__domains__planning__weekly_distribution.py.txt"
    namespace = {"__name__": "frozen_calendar_search_6_2"}
    exec(compile(source.read_text(encoding="utf-8"), str(source), "exec"), namespace)
    old = namespace["distribute_week"]
    def run(mode):
        if mode == "baseline": return old(week, ctx, config)
        if mode == "off": return distribute_week(week, ctx, config)
        with capture_calendar_search(): return distribute_week(week, ctx, config)
    modes = ("baseline", "off", "on")
    for mode in modes: run(mode)
    samples = {m: [] for m in modes}
    expected = run("baseline").model_dump_json()
    for _ in range(5):
        for mode in modes:
            start = time.perf_counter(); result = run(mode); elapsed = time.perf_counter() - start
            assert result.model_dump_json() == expected
            samples[mode].append(elapsed)
    peaks = {}
    for mode in modes:
        tracemalloc.start(); run(mode); _, peaks[mode] = tracemalloc.get_traced_memory(); tracemalloc.stop()
    medians = {m: statistics.median(v) for m,v in samples.items()}
    result = {"scope": "One synthetic explicit six-session week, same input, five sequential samples per mode after warmup; no statistical confidence claim",
        "seconds": samples, "median_seconds": medians, "peak_traced_bytes": peaks,
        "on_vs_off_percent": (medians["on"] / medians["off"] - 1) * 100,
        "on_vs_original_percent": (medians["on"] / medians["baseline"] - 1) * 100,
        "off_vs_original_percent": (medians["off"] / medians["baseline"] - 1) * 100,
        "memory_scope": "One separately traced call per mode; tracemalloc overhead not included in time samples"}
    (OUT / "block6-2-performance.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


def export():
    checks = {}; statuses = Counter(); stops = Counter(); reasons = Counter(); attempts = Counter()
    nodes = leaves = cutoffs = probes = branches = 0
    for name in SCENARIOS:
        before = (OUT / f"block4b5-{name}-artifact.json").read_bytes()
        off = (OUT / f"block6-2-{name}-off.json").read_bytes()
        on = (OUT / f"block6-2-{name}-on.json").read_bytes()
        assert before == off == on, name
        rows = json.loads((OUT / f"block6-2-{name}-on-diagnostics.json").read_text(encoding="utf-8"))
        assert rows
        for d in rows:
            statuses[d["outcome"]] += 1; stops[d["termination"]] += 1; attempts[d["attempt"]] += 1
            nodes += d["states_visited"]; leaves += d["complete_assignments_evaluated"]
            cutoffs += d["limit_cutoffs"]; probes += d["domain_probes"]; branches += d["branch_attempts"]
            assert d["global_feasibility"] == "NOT_EVALUATED"
            for reason in d["domain_rejections"] + d["branch_rejections"]: reasons[reason["reason"]] += reason["count"]
        checks[name] = {"artifact_bytes_equal_to_previous_and_off": True, "workouts_and_order_equal": True,
            "fingerprints_equal": True, "protected_strength_report_bytes_equal": True, "diagnostic_attempts": len(rows)}
    result = {"scenarios": checks, "outcomes": dict(statuses), "terminations": dict(stops), "attempts": dict(attempts),
        "states_visited": nodes, "complete_assignments": leaves, "limit_cutoffs": cutoffs,
        "domain_probes": probes, "branch_attempts": branches, "first_failure_rejections": dict(reasons),
        "global_infeasibility_not_claimed": True, "database_reads": 0, "real_data_writes": 0, "acceptances": 0}
    (OUT / "block6-2-validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--worker", choices=SCENARIOS)
    parser.add_argument("--enabled", action="store_true"); parser.add_argument("--performance", action="store_true")
    args = parser.parse_args()
    if args.worker: worker(args.worker, args.enabled); return
    if args.performance: performance(); return
    for name in SCENARIOS:
        for enabled in (False, True):
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", name] + (["--enabled"] if enabled else []), cwd=ROOT / "backend", check=True)
    export()


if __name__ == "__main__": main()
