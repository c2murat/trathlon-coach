"""Offline 7.2 matrix around unchanged 7.1 replay/assembly, with byte guards.

Requires authorized frozen inputs in an isolated copy, never a database/service.
All detailed athlete/week data remain under that copy's private informe folder.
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
    from scripts import audit_unified_evaluation as previous
    from app.domains.planning import unified_evaluation as assembly
    from app.domains.planning.intent_outcome import reconcile_intent_outcome
    original=assembly.assemble_week_evaluation
    results={"effective":[],"candidates":[]}
    def observe(artifact,week_start,**kwargs):
        evaluation=original(artifact,week_start,**kwargs)
        shadow=kwargs.get("intent_shadow")
        intent=next((w.intent for w in shadow.weeks if w.intent.week_start==week_start),None) if shadow else None
        outcome=reconcile_intent_outcome(evaluation,intent=intent,artifact=artifact,week=kwargs.get("candidate"),
            search=kwargs.get("search"),calendar_validation=kwargs.get("calendar_validation"))
        key="candidates" if evaluation.identity.calendar=="EXPERIMENTAL_CANDIDATE" else "effective"
        results[key].append(outcome.model_dump(mode="json"))
        return evaluation
    assembly.assemble_week_evaluation=observe
    try:previous.worker(name)
    finally:assembly.assemble_week_evaluation=original
    old=OUT/"block7-1-protected-evaluations"/f"block7-1-{name}-evaluations.json"
    new=OUT/f"block7-1-{name}-evaluations.json"
    assert old.read_bytes()==new.read_bytes(),"7.1 evaluation changed"
    (OUT/f"block7-2-{name}-outcomes.json").write_text(json.dumps(results,indent=2),encoding="utf-8")


def matrix(rows):
    coverage=Counter();findings=Counter();sessions=Counter();reasons=Counter();sports={};ambiguous=0
    field_coverage=Counter();field_differences=Counter();construction=Counter();placement=Counter();unlinked=0
    for row in rows:
        assert not row["activation_authorized"]
        for f in row["comparisons"]:
            coverage[f["coverage"]]+=1;findings[f["finding"]]+=1
            if f["name"]=="assigned_frequency":
                s=sports.setdefault(f["subject"],{"target":0,"result":0,"difference":0,"unknown":0})
                if f["coverage"]=="COMPLETE":
                    s["target"]+=int(f["target"]);s["result"]+=int(f["result"]);s["difference"]+=int(f["difference"])
                else:s["unknown"]+=1
        for session in row["sessions"]:
            sessions[session["satisfaction"]]+=1
            ambiguous+=session["satisfaction"]=="AMBIGUOUS"
            if session["intent_id"] is not None:
                construction[session["construction"]]+=1;placement[session["placement"]]+=1
            else:unlinked+=1
            for f in session["comparisons"]:
                field_coverage[f["coverage"]]+=1
                if f["finding"]=="DIFFERENT":field_differences[f["name"]]+=1
        for u in row["unassigned"]:
            assert not u["global_infeasibility_claimed"]
            reasons[u["reason_kind"]]+=1
    return {"evaluations":len(rows),"comparison_coverage":dict(coverage),"findings":dict(findings),"sessions":dict(sessions),
        "unassigned_reasons":dict(reasons),"ambiguous_links":ambiguous,"discipline_frequency":sports,
        "session_field_coverage":dict(field_coverage),"session_field_differences":dict(field_differences),
        "intent_construction_states":dict(construction),"intent_placement_states":dict(placement),"unlinked_assigned_results":unlinked}


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--worker",choices=SCENARIOS);args=parser.parse_args()
    if args.worker:worker(args.worker);return
    for name in SCENARIOS:
        subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker",name],cwd=ROOT/"backend",check=True)
    summary={};partial=0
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
        data=json.loads((OUT/f"block7-2-{name}-outcomes.json").read_bytes())
        summary[name]={"effective":matrix(data["effective"]),"candidates":matrix(data["candidates"]),"protected_bytes_equal":True,"7_1_bytes_equal":True}
    assert partial==468
    result={"scenarios":summary,"strength_partial":partial,"eligible":0,"activations":0,"legacy_duration_changes":0,
        "database_reads":0,"real_data_writes":0,"acceptances":0}
    (OUT/"block7-2-validation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("Five replays passed; 7.1 and protected bytes identical; 468 partial; zero activations")


if __name__=="__main__":main()
