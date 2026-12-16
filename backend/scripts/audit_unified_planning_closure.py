"""Offline integration closure using frozen replay inputs, never application IO.

Run inside an isolated copy with prior private baselines. Measurements describe
this audit, not a production benchmark. Detailed evaluation identities stay local.
"""
import argparse
import ast
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "informe"
COMPONENTS = ("unified_evaluation", "intent_outcome", "load_outcome", "unified_diagnostics")
SCENARIOS = ("current-null", "current-target6", "reference-target6", "reference-race-cap", "double-target6")


def audit_imports():
    app = ROOT / "backend/app"
    consumers = {name: [] for name in COMPONENTS}
    edges = {}
    for path in app.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for name in COMPONENTS:
            if name in text:
                assert path.stem in COMPONENTS or path==app/"application"/"preview_evaluation.py", "PRODUCTIVE_SHADOW_CONSUMER"
                consumers[name].append(path.relative_to(app).as_posix())
        if path.stem in COMPONENTS:
            imports = []
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.ImportFrom) and node.module:
                    imports.append(node.module)
                elif isinstance(node, ast.Import):
                    imports.extend(a.name for a in node.names)
            edges[path.stem] = sorted({i.rsplit(".", 1)[-1] for i in imports if i.rsplit(".", 1)[-1] in COMPONENTS})
    def visit(name, stack):
        assert name not in stack, "SHADOW_DEPENDENCY_CYCLE"
        for other in edges[name]:
            visit(other, stack + (name,))
    for name in COMPONENTS:
        visit(name, ())
    return {"consumers": {k: sorted(v) for k, v in consumers.items()}, "component_imports": edges,
            "productive_consumers": 0, "component_cycles": 0}


def worker(name):
    from scripts import audit_unified_diagnostics as previous
    from app.domains.planning import unified_evaluation, intent_outcome, load_outcome, unified_diagnostics
    from app.domains.planning.contracts import context_fingerprint
    bindings = ((unified_evaluation, "assemble_week_evaluation"), (intent_outcome, "reconcile_intent_outcome"),
                (load_outcome, "reconcile_load"), (unified_diagnostics, "generate_unified_diagnostics"))
    originals = []; metrics = {}; serialized = Counter()
    def checked(original, key):
        metrics[key] = {"calls": 0, "repeats": 0, "first_seconds": 0.0, "repeat_seconds": 0.0}
        def call(*args, **kwargs):
            m = metrics[key]
            # Every output is checked against its previous frozen replay below.
            # Additionally repeat one same-input call per component/scenario.
            probe = m["calls"] == 0
            before = context_fingerprint((args, kwargs)) if probe else None
            start = perf_counter(); first = original(*args, **kwargs); elapsed = perf_counter() - start
            if probe:
                start = perf_counter(); repeated = original(*args, **kwargs); repeat_elapsed = perf_counter() - start
                assert first.model_dump_json() == repeated.model_dump_json(), "NONDETERMINISTIC_SHADOW_RESULT"
                assert context_fingerprint((args, kwargs)) == before, "SHADOW_INPUT_MUTATION"
                m["repeats"] += 1; m["repeat_seconds"] += repeat_elapsed
            m["calls"] += 1; m["first_seconds"] += elapsed
            serialized[key] += len(first.model_dump_json().encode("utf-8"))
            return first
        return call
    start = perf_counter()
    try:
        for module, attribute in bindings:
            original = getattr(module, attribute); originals.append((module, attribute, original))
            setattr(module, attribute, checked(original, module.__name__.rsplit(".", 1)[-1]))
        previous.worker(name)
    finally:
        for module, attribute, original in reversed(originals):
            setattr(module, attribute, original)
    for suffix in ("diagnostics", "reuse"):
        file = f"block7-4-{name}-{suffix}.json"
        assert (OUT / "block7-4-protected-outputs" / file).read_bytes() == (OUT / file).read_bytes(), "7.4_BYTES_CHANGED"
    paths = (f"block7-1-{name}-evaluations.json", f"block7-2-{name}-outcomes.json",
             f"block7-3-{name}-loads.json", f"block7-4-{name}-diagnostics.json")
    snapshots = [json.loads((OUT / p).read_bytes()) for p in paths]
    counts = Counter(); coverage = Counter(); findings = Counter(); residuals = Counter()
    for route in ("effective", "candidates"):
        groups = [s[route] for s in snapshots]
        assert len({len(g) for g in groups}) == 1
        for e, o, l, d in zip(*groups):
            assert e["identity"] == o["identity"] == l["identity"] == d["identity"]
            assert o["evaluation_fingerprint"] == l["evaluation_fingerprint"] == d["evaluation_fingerprint"] == e["fingerprint"]
            assert l["outcome_fingerprint"] == d["outcome_fingerprint"] == o["fingerprint"]
            assert d["load_fingerprint"] == l["fingerprint"]
            assert not any(r["activation_authorized"] for r in (e, o, l, d)) and not d["acceptance_effect"]
            # 7.1 also inventories competition markers; 7.2/7.3 describe training.
            session_keys = [{(r["intent_id"], r["result_index"]) for r in report["sessions"]
                             if r["construction"] != "NOT_APPLICABLE"} for report in (e, o, l)]
            assert session_keys[0] == session_keys[1] == session_keys[2]
            assert len({n["identifier"] for n in d["notices"]}) == len(d["notices"])
            assert all(n["identity"] == e["identity"] for n in d["notices"])
            counts[route] += 1
            if route == "effective":
                for s in o["sessions"]:
                    if s["intent_id"] is not None:
                        counts["built"] += s["construction"] == "BUILT"
                        counts["assigned"] += s["placement"] == "ASSIGNED"
                for u in o["unassigned"]:
                    counts["unassigned"] += 1
                    assert not u["global_infeasibility_claimed"]
                    assert u["reason_kind"] == "HARD_CAP_PROVEN"
                    notices = [n for n in d["notices"] if n["code"] == "SESSION_UNASSIGNED" and n["subject"] == u["intent_id"]]
                    assert len(notices) == 1
                    assert {"unified_evaluation", "intent_outcome", "load_outcome", "unassigned_estimates"} <= {s["source"] for s in notices[0]["evidence"]}
            else:
                assert all(s["construction"] == "UNKNOWN" for s in o["sessions"])
                counts["candidate_unknown_lineages"] += len(o["sessions"])
                assert not any(x["source"]["source"] in {"artifact", "result_week", "strength_timing_shadow"} for x in d["original_diagnostics"])
            for c in l["comparisons"]:
                coverage[f"{route}:{c['fact']['coverage']}"] += 1
            for c in o["comparisons"]:
                findings[f"{route}:{c['finding']}"] += 1
            for r in l["relations"]:
                assert not r["causal_claimed"]
                residuals[f"{route}:" + ("unknown" if r["residual"] is None else "zero" if Decimal(r["residual"]) == 0 else "nonzero")] += 1
    result = {"counts": dict(counts), "load_comparison_coverage": dict(coverage), "intent_findings": dict(findings),
              "arithmetic_residuals": dict(residuals), "timing": metrics, "serialized_output_bytes": dict(serialized),
              "audit_wall_seconds": perf_counter() - start, "protected_7_4_bytes_equal": True,
              "measurement_limits": "Concurrent offline replay; hash/serialization checks and duplicate validation calls excluded from per-component first_seconds. Serialized bytes are not peak memory or production latency."}
    (OUT / f"block7-5-{name}-integration.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--worker", choices=SCENARIOS); args = parser.parse_args()
    if args.worker:
        worker(args.worker); return
    imports = audit_imports()
    for name in SCENARIOS:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", name], cwd=ROOT / "backend", check=True)
    counts = Counter(); timing = {}; scenarios = {}
    for name in SCENARIOS:
        row = json.loads((OUT / f"block7-5-{name}-integration.json").read_bytes()); scenarios[name] = row; counts.update(row["counts"])
        for key, values in row["timing"].items():
            target = timing.setdefault(key, Counter()); target.update(values)
    assert counts == Counter(effective=239, candidates=8, built=1390, assigned=1389, unassigned=1, candidate_unknown_lineages=44)
    assert all(v["calls"] == 247 and v["repeats"] == 5 for v in timing.values())
    result = {"counts": dict(counts), "imports": imports, "timing": {k: dict(v) for k, v in timing.items()},
              "scenarios": scenarios, "production_changes": 0, "acceptances": 0, "activation_authorized": False}
    (OUT / "block7-5-validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Five integration replays passed; 239+8 chains deterministic; 7.1-7.4 bytes preserved; shadow isolated")


if __name__ == "__main__":
    main()
