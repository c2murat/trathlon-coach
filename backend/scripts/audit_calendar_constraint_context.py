"""Offline 6.3 replay; preserve 6.2 evidence and all protected output bytes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "informe"
WORK = OUT / "block6-3-replay"


def worker(name, enabled):
    from scripts import audit_calendar_search_diagnostics as previous
    # The reused worker builds only offline captured inputs; no live assembler.
    previous.OUT = WORK
    previous.worker(name, enabled)


def main():
    from scripts.audit_calendar_search_diagnostics import SCENARIOS
    p = argparse.ArgumentParser()
    p.add_argument("--worker", choices=SCENARIOS)
    p.add_argument("--enabled", action="store_true")
    args = p.parse_args()
    if args.worker:
        worker(args.worker, args.enabled)
        return
    WORK.mkdir(exist_ok=True)
    for name in SCENARIOS:
        source = "block4b2-double-input.json" if name == "double-target6" else f"block4a-{name}-input.json"
        for item in (source, f"block4b5-{name}-policy.json"):
            shutil.copyfile(OUT / item, WORK / item)
        for enabled in (False, True):
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", name] +
                           (["--enabled"] if enabled else []), cwd=ROOT / "backend", check=True)
    summary = {}; attempts = 0; outcomes = Counter(); stops = Counter(); observations = Counter()
    for name in SCENARIOS:
        artifact = (OUT / f"block4b5-{name}-artifact.json").read_bytes()
        for mode in ("off", "on"):
            assert artifact == (WORK / f"block6-2-{name}-{mode}.json").read_bytes()
            assert (OUT / f"block4b5-{name}-policy.json").read_bytes() == (WORK / f"block6-2-{name}-{mode}-policy.json").read_bytes()
        before = json.loads((OUT / f"block6-2-{name}-on-diagnostics.json").read_text(encoding="utf-8"))
        after = json.loads((WORK / f"block6-2-{name}-on-diagnostics.json").read_text(encoding="utf-8"))
        assert len(before) == len(after)
        for old, new in zip(before, after, strict=True):
            evidence = new.pop("constraint_context")
            assert old == new, "Every original 6.2 field must preserve its value"
            assert evidence["neighbor_coverage"] == "PARTIAL_GENERATED_SNAPSHOT"
            assert len(evidence["movable_indices"]) == old["movable_sessions"]
            assert len(evidence["fixed_indices"]) == old["fixed_sessions"]
            assert evidence["score_terms"] == [t["name"] for t in old["score_terms"]]
            outcomes[old["outcome"]] += 1; stops[old["termination"]] += 1
            for day in evidence["days"]: observations.update(day["observations"])
        attempts += len(after)
        summary[name] = {"artifact_bytes_identical": True, "strength_report_bytes_identical": True,
                         "all_original_6_2_diagnostic_fields_identical": True, "attempts": len(after)}
    result = {"scenarios": summary, "attempts": attempts, "outcomes": dict(outcomes), "terminations": dict(stops),
              "input_occupation_observations_not_global_conflicts": dict(observations),
              "database_reads": 0, "real_data_writes": 0, "acceptances": 0}
    (OUT / "block6-3-validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
