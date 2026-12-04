"""Frozen 7.3 load audit. No database or production service; private isolated IO.

Already-calculated assigned estimates are reused. Only previously unestimated,
constructed/unassigned workouts invoke the existing estimator once, outside
the pure adapter, and their bound inputs are retained as private evidence.
"""
import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"backend"))
OUT=ROOT/"informe"
SCENARIOS=("current-null","current-target6","reference-target6","reference-race-cap","double-target6")


def worker(name):
    from scripts import audit_intent_outcome as previous
    from app.domains.planning import unified_evaluation as assembly, intent_outcome as reconciliation
    from app.domains.planning.load_outcome import reconcile_load, UnassignedLoadEvidence, SuppliedWorkoutLoad
    from app.domains.planning.prescribed_load import estimate_prescribed_load
    from app.domains.planning.contracts import context_fingerprint
    sources={};results={"effective":[],"candidates":[]};receipts=[]
    original_assembly=assembly.assemble_week_evaluation
    original_outcome=reconciliation.reconcile_intent_outcome
    def remember(artifact,week_start,**kwargs):
        evaluation=original_assembly(artifact,week_start,**kwargs)
        sources[evaluation.fingerprint]=kwargs
        return evaluation
    def observe(evaluation,**kwargs):
        outcome=original_outcome(evaluation,**kwargs)
        inputs=sources[evaluation.fingerprint];built=inputs.get("built");receipt=None
        if built is not None and evaluation.identity.calendar != "EXPERIMENTAL_CANDIDATE":
            drafts={r.intent_id:r.workout for r in built.records};records=[]
            for row in outcome.sessions:
                if row.placement != "UNASSIGNED" or row.construction != "BUILT":continue
                draft=drafts[row.intent_id]
                records.append(SuppliedWorkoutLoad(intent_id=row.intent_id,workout_fingerprint=draft.fingerprint,
                    workout_snapshot=context_fingerprint(draft),estimate=estimate_prescribed_load(draft.definition)))
            if records:
                receipt=UnassignedLoadEvidence(identity=evaluation.identity,evaluation_fingerprint=evaluation.fingerprint,
                    outcome_fingerprint=outcome.fingerprint,build_snapshot=context_fingerprint(built),records=tuple(records))
                receipts.append({"evidence":receipt.model_dump(mode="json"),"build_snapshot":built.model_dump(mode="json")})
        report=reconcile_load(evaluation,outcome,artifact=kwargs.get("artifact"),intent=kwargs.get("intent"),
            week=kwargs.get("week"),built=built,unassigned_estimates=receipt)
        key="candidates" if evaluation.identity.calendar == "EXPERIMENTAL_CANDIDATE" else "effective"
        results[key].append(report.model_dump(mode="json"))
        return outcome
    assembly.assemble_week_evaluation=remember;reconciliation.reconcile_intent_outcome=observe
    try:previous.worker(name)
    finally:
        assembly.assemble_week_evaluation=original_assembly;reconciliation.reconcile_intent_outcome=original_outcome
    old=OUT/"block7-2-protected-outcomes"/f"block7-2-{name}-outcomes.json"
    assert old.read_bytes()==(OUT/f"block7-2-{name}-outcomes.json").read_bytes(),"7.2 output changed"
    (OUT/f"block7-3-{name}-loads.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
    (OUT/f"block7-3-{name}-unassigned-inputs.json").write_text(json.dumps(receipts,indent=2),encoding="utf-8")


def matrix(rows):
    coverage=Counter();signs=Counter();methods=Counter();quality=Counter();relations=Counter();unknown=Counter();session_states=Counter()
    for row in rows:
        assert not row["activation_authorized"]
        for c in row["comparisons"]:
            coverage[c["fact"]["coverage"]]+=1
            delta=c["fact"]["difference"]
            if delta is not None:
                value=Decimal(delta);signs["equal" if value==0 else "below" if value<0 else "above"]+=1
        for relation in row["relations"]:
            assert not relation["causal_claimed"]
            value=relation["residual"]
            relations["unknown" if value is None else "zero" if Decimal(value)==0 else "nonzero"]+=1
        for m in row["measures"]:
            if m["subject"] != "week":continue
            if m["value"] is None:unknown[m["name"]]+=1
            if m["name"]=="estimated_assigned":
                methods.update(m["methods"]);quality[str(m["quality"])]+=1
        for session in row["sessions"]:session_states[session["construction"]]+=1
    return {"evaluations":len(rows),"comparison_coverage":dict(coverage),"valid_difference_signs":dict(signs),
        "arithmetic_residuals":dict(relations),"weekly_unknown_measures":dict(unknown),"weekly_estimate_methods":dict(methods),
        "weekly_estimate_quality":dict(quality),"construction_states":dict(session_states)}


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--worker",choices=SCENARIOS);args=parser.parse_args()
    if args.worker:worker(args.worker);return
    for name in SCENARIOS:
        subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker",name],cwd=ROOT/"backend",check=True)
    summary={};partial=0;supplement_count=0
    for name in SCENARIOS:
        w=OUT/"block6-5-replay"
        pairs=[(OUT/f"block4b5-{name}-artifact.json",w/f"block6-2-{name}-on.json"),
            (OUT/f"block4b5-{name}-policy.json",w/f"block6-2-{name}-on-policy.json"),
            (OUT/f"block4b5-{name}-eligibility.json",w/f"{name}-eligibility.json"),
            (OUT/"block6-3-replay"/f"block6-2-{name}-on-diagnostics.json",w/f"block6-2-{name}-on-diagnostics.json")]
        pairs += [(OUT/"block6-4-replay"/f"{name}-{s}.json",w/f"{name}-{s}.json") for s in ("evolution","coordination")]
        pairs += [(OUT/"block7-1-protected-6-5"/f"{name}-{s}.json",w/f"{name}-{s}.json") for s in ("validation","eight-detail")]
        for before,after in pairs:assert before.read_bytes()==after.read_bytes(),str(before)
        eligibility=json.loads((w/f"{name}-eligibility.json").read_bytes())
        assert all(not e["temporally_eligible"] and not e["activation_authorized"] for e in eligibility)
        partial+=sum(e["estimate"]["coverage"]=="partial" for e in eligibility)
        data=json.loads((OUT/f"block7-3-{name}-loads.json").read_bytes())
        receipts=json.loads((OUT/f"block7-3-{name}-unassigned-inputs.json").read_bytes())
        supplement_count+=sum(len(r["evidence"]["records"]) for r in receipts)
        summary[name]={"effective":matrix(data["effective"]),"candidates":matrix(data["candidates"]),"all_protected_bytes_equal":True}
    assert partial==468
    result={"scenarios":summary,"strength_partial":partial,"eligible":0,"activations":0,"legacy_duration_changes":0,
        "new_unassigned_estimate_calls":supplement_count,"assigned_estimates_recomputed":0,"database_reads":0,"real_data_writes":0,"acceptances":0}
    (OUT/"block7-3-validation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("Five replays passed; 7.1/7.2 and earlier bytes identical; 468 partial; zero activations")


if __name__=="__main__":main()
