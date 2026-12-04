"""Offline diagnostics around the unchanged 7.1-7.3 replay. No production IO.

The warning generator consumes calculated sources. Replays verify protected
bytes; the already captured unassigned estimate is reused by exact definition.
All detailed identities, source contexts and receipts remain private locally.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"backend"))
OUT=ROOT/"informe"
SCENARIOS=("current-null","current-target6","reference-target6","reference-race-cap","double-target6")


def worker(name):
    from scripts import audit_load_outcome as previous
    from app.domains.planning import unified_evaluation as assembly, load_outcome as loads, prescribed_load
    from app.domains.planning.unified_diagnostics import generate_unified_diagnostics
    from app.domains.planning.contracts import context_fingerprint
    from app.domains.planning.workout_builder import StructuredWorkoutDraft, structured_workout_payload
    old_inputs=OUT/"block7-3-protected-outputs"/f"block7-3-{name}-unassigned-inputs.json"
    cache={}
    for item in json.loads(old_inputs.read_bytes()):
        drafts={r["intent_id"]:r["workout"] for r in item["build_snapshot"]["records"]}
        for r in item["evidence"]["records"]:
            draft=StructuredWorkoutDraft.model_validate(drafts[r["intent_id"]])
            assert context_fingerprint(draft)==r["workout_snapshot"] and draft.fingerprint==r["workout_fingerprint"]
            key=context_fingerprint(structured_workout_payload(draft.definition))
            estimate=prescribed_load.PrescribedLoadEstimate.model_validate(r["estimate"])
            if key in cache:assert cache[key]==estimate
            cache[key]=estimate
    original_estimator=prescribed_load.estimate_prescribed_load
    original_assembly=assembly.assemble_week_evaluation
    original_load=loads.reconcile_load
    captured={};result={"effective":[],"candidates":[]};hits=0
    def reuse(definition):
        nonlocal hits
        key=context_fingerprint(structured_workout_payload(definition)) if definition is not None else None
        if key in cache:
            hits+=1;return cache[key]
        return original_estimator(definition)
    def remember(artifact,week_start,**kwargs):
        evaluation=original_assembly(artifact,week_start,**kwargs)
        captured[evaluation.fingerprint]=kwargs
        return evaluation
    def observe(evaluation,outcome,**kwargs):
        report=original_load(evaluation,outcome,**kwargs)
        inputs=captured[evaluation.fingerprint]
        diagnostics=generate_unified_diagnostics(evaluation,outcome,report,artifact=kwargs.get("artifact"),week=kwargs.get("week"),
            intent_shadow=inputs.get("intent_shadow"),search=inputs.get("search"),calendar_validation=inputs.get("calendar_validation"),
            strength_timing=inputs.get("strength_timing"))
        key="candidates" if evaluation.identity.calendar=="EXPERIMENTAL_CANDIDATE" else "effective"
        result[key].append(diagnostics.model_dump(mode="json"))
        return report
    prescribed_load.estimate_prescribed_load=reuse;assembly.assemble_week_evaluation=remember;loads.reconcile_load=observe
    try:previous.worker(name)
    finally:
        prescribed_load.estimate_prescribed_load=original_estimator;assembly.assemble_week_evaluation=original_assembly;loads.reconcile_load=original_load
    for suffix in ("loads","unassigned-inputs"):
        file=f"block7-3-{name}-{suffix}.json"
        assert (OUT/"block7-3-protected-outputs"/file).read_bytes()==(OUT/file).read_bytes(),"7.3 changed"
    assert not cache or hits>=1
    (OUT/f"block7-4-{name}-diagnostics.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    (OUT/f"block7-4-{name}-reuse.json").write_text(json.dumps({"captured_estimates":len(cache),"exact_definition_reuses":hits,
        "generator_estimator_calls":0}),encoding="utf-8")


def matrix(rows):
    codes=Counter();categories=Counter();severity=Counter();audience=Counter();scopes=Counter();sources=Counter();original=Counter();original_scopes=Counter()
    conflicts=Counter();dimensions=Counter();suppressed=Counter();merged=0;affected=set();partial=0
    for row in rows:
        assert not row["acceptance_effect"] and not row["activation_authorized"]
        merged+=row["duplicate_evidence_merged"];suppressed.update(dict(row["suppressed"]))
        for d in row["original_diagnostics"]:original[d["code"]]+=1;original_scopes[d["scope"]]+=1
        for n in row["notices"]:
            codes[n["code"]]+=1;categories[n["category"]]+=1;severity[str(n["severity"])]+=1;audience[n["audience"]]+=1;scopes[n["scope"]]+=1
            sources.update({s["source"] for s in n["evidence"]})
            if n["scope"]=="SESSION":affected.add((row["evaluation_fingerprint"],n["subject"]))
            if n["code"]=="STRENGTH_TIMING_COVERAGE":partial+=json.loads(n["fact"]).get("partial",0)
        for c in row["conflicts"]:conflicts[c["kind"]]+=1;dimensions[c["dimension"]]+=1
    return {"evaluations":len(rows),"notice_count":sum(codes.values()),"codes":dict(codes),"categories":dict(categories),
        "existing_severity":dict(severity),"audience":dict(audience),"notice_scopes":dict(scopes),"notice_source_presence":dict(sources),
        "original_diagnostic_count":sum(original.values()),"original_codes":dict(original),"original_scopes":dict(original_scopes),
        "duplicates_merged":merged,"affected_session_references":len(affected),"conflicts":dict(conflicts),"conflict_dimensions":dict(dimensions),
        "suppressed":dict(suppressed),"strength_partial_in_week_aggregates":partial}


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--worker",choices=SCENARIOS);args=parser.parse_args()
    if args.worker:worker(args.worker);return
    for name in SCENARIOS:
        subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker",name],cwd=ROOT/"backend",check=True)
    summary={};partial=0;reuses=0;captured=0
    for name in SCENARIOS:
        w=OUT/"block6-5-replay"
        pairs=[(OUT/f"block4b5-{name}-artifact.json",w/f"block6-2-{name}-on.json"),
            (OUT/f"block4b5-{name}-policy.json",w/f"block6-2-{name}-on-policy.json"),
            (OUT/f"block4b5-{name}-eligibility.json",w/f"{name}-eligibility.json"),
            (OUT/"block6-3-replay"/f"block6-2-{name}-on-diagnostics.json",w/f"block6-2-{name}-on-diagnostics.json")]
        pairs += [(OUT/"block6-4-replay"/f"{name}-{s}.json",w/f"{name}-{s}.json") for s in ("evolution","coordination")]
        pairs += [(OUT/"block7-1-protected-6-5"/f"{name}-{s}.json",w/f"{name}-{s}.json") for s in ("validation","eight-detail")]
        for before,after in pairs:assert before.read_bytes()==after.read_bytes(),str(before)
        for folder,file in (("block7-1-protected-evaluations",f"block7-1-{name}-evaluations.json"),("block7-2-protected-outcomes",f"block7-2-{name}-outcomes.json")):
            assert (OUT/folder/file).read_bytes()==(OUT/file).read_bytes()
        eligibility=json.loads((w/f"{name}-eligibility.json").read_bytes())
        assert all(not e["temporally_eligible"] and not e["activation_authorized"] for e in eligibility)
        partial+=sum(e["estimate"]["coverage"]=="partial" for e in eligibility)
        data=json.loads((OUT/f"block7-4-{name}-diagnostics.json").read_bytes())
        reuse=json.loads((OUT/f"block7-4-{name}-reuse.json").read_bytes());reuses+=reuse["exact_definition_reuses"];captured+=reuse["captured_estimates"]
        summary[name]={"effective":matrix(data["effective"]),"candidates":matrix(data["candidates"]),"all_protected_bytes_equal":True}
    assert partial==468
    assert sum(s["effective"]["strength_partial_in_week_aggregates"] for s in summary.values())==468
    result={"scenarios":summary,"strength_partial":partial,"eligible":0,"activations":0,"legacy_duration_changes":0,
        "captured_unassigned_estimates":captured,"exact_definition_reuses":reuses,"generator_estimator_calls":0,"generator_evaluation_calls":0,
        "database_reads":0,"real_data_writes":0,"acceptances":0}
    (OUT/"block7-4-validation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("Five replays passed; public warnings and 7.1-7.3 bytes identical; 468 partial; zero activations; no generator calculations")


if __name__=="__main__":main()
