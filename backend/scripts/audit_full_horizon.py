"""8.1 offline comparison of complete, equivalent frozen planning horizons.

No planner, public contract, acceptance gate or activation policy is added.
Detailed snapshots stay inside the isolated copy. RSS/time are observations,
never deterministic evaluation inputs. Run only with authorized frozen inputs.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import ctypes
from datetime import timedelta
from decimal import Decimal
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "informe"
SCENARIOS = ("current-null", "current-target6", "reference-target6", "reference-race-cap", "double-target6")


def rss():
    """Current and process-lifetime peak working set, Windows; explicit absence elsewhere."""
    if sys.platform != "win32":
        return None
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("peak", "working", "peak_pool", "pool", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]
    row = Counters(); row.cb = ctypes.sizeof(row)
    handle = ctypes.windll.kernel32.GetCurrentProcess
    handle.restype = wintypes.HANDLE
    info=ctypes.windll.psapi.GetProcessMemoryInfo
    info.argtypes=(wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD);info.restype=wintypes.BOOL
    if not info(handle(), ctypes.byref(row), row.cb):
        return None
    return {"current": row.working, "process_peak": row.peak}


class Measurements:
    def __init__(self):
        self.samples = defaultdict(list); self.stack = []

    @contextmanager
    def measure(self, key):
        before = rss(); start = perf_counter(); frame = [0.0]; self.stack.append(frame)
        try:
            yield
        finally:
            elapsed = perf_counter() - start; self.stack.pop()
            if self.stack: self.stack[-1][0] += elapsed
            after = rss()
            self.samples[key].append({"seconds": elapsed, "exclusive_seconds": elapsed-frame[0],
                "rss_before": before, "rss_after": after})

    def wrap(self, function, label):
        def call(*args, **kwargs):
            key = label(args, kwargs) if callable(label) else label
            with self.measure(key): return function(*args, **kwargs)
        return call


def summarize_samples(rows):
    times = sorted(r["seconds"] for r in rows)
    deltas = [r["rss_after"]["current"]-r["rss_before"]["current"] for r in rows if r["rss_before"] and r["rss_after"]]
    return {"calls": len(rows), "seconds": sum(times), "exclusive_seconds": sum(r["exclusive_seconds"] for r in rows),
        "median_seconds": statistics.median(times) if times else None,
        "p95_descriptive_seconds": times[math.ceil(.95*len(times))-1] if len(times)>=20 else None,
        "rss_delta_min": min(deltas) if deltas else None, "rss_delta_max": max(deltas) if deltas else None,
        "first_call_seconds": rows[0]["seconds"] if rows else None,
        "limitation": "Heterogeneous weeks, not independent benchmark repetitions; RSS deltas include allocator retention, not transient per-call peak."}


def week_features(week, context, config):
    from app.domains.planning.session_compatibility import daily_capacity, pair_cost
    training = [s for s in week.sessions if s.discipline != "competition"]
    slots = {s.weekday: s for s in context.preferences.availability_slots}
    days = []
    for offset in range((week.week_end-week.week_start).days+1):
        day = week.week_start+timedelta(days=offset); group = [s for s in week.sessions if s.date==day]
        rows = [s for s in group if s.discipline!="competition"]; slot = slots.get(day.weekday())
        days.append({"offset": offset, "weekday": day.weekday(), "roles": [s.session_type.value for s in group],
            "disciplines": [s.discipline for s in group], "sessions": len(group),
            "known_minutes": sum(s.target_duration_minutes for s in rows if s.target_duration_minutes is not None),
            "duration_complete": all(s.target_duration_minutes is not None for s in rows),
            "available_minutes": slot.available_minutes if slot else 0,
            "daily_capacity": daily_capacity(context,slot,config) if slot else context.preferences.max_sessions_per_day,
            "compatible_pairs": all(pair_cost(s,t,context) is not None for i,s in enumerate(rows) for t in rows[:i]),
            "key_sessions": sum(s.key_session for s in rows), "preferred_free": day.weekday() in context.preferences.preferred_rest_days})
    return {"training": len(training), "frequency": dict(sorted(Counter(s.discipline for s in training).items())),
        "roles": dict(sorted(Counter(s.session_type.value for s in training).items())),
        "minutes": sum(s.target_duration_minutes for s in training) if all(s.target_duration_minutes is not None for s in training) else None,
        "minutes_by_sport": {sport: sum(s.target_duration_minutes for s in training if s.discipline==sport)
            if all(s.target_duration_minutes is not None for s in training if s.discipline==sport) else None for sport in sorted({s.discipline for s in training})},
        "allocated_load": str(sum((s.target_load for s in training),Decimal(0))) if all(s.target_load is not None for s in training) else None,
        "key": sum(s.key_session for s in training), "priority": sum(s.priority.value in {"KEY","REQUIRED"} for s in training),
        "long": sum(s.session_type.value in {"RUN_LONG","BIKE_LONG"} for s in training),
        "recovery": sum(s.purpose.value=="RECOVERY" for s in training), "strength": sum(s.discipline=="strength" for s in training),
        "competition": len(week.sessions)-len(training), "fixed": sum(not s.flexible or s.discipline=="competition" for s in week.sessions),
        "double_days": sum(d["sessions"]>1 for d in days), "explicit_bricks": 0,
        "brick_scope": "No combined brick SessionType in this domain; bike/run remain separate sessions", "days": days}


def compare_horizon(artifact, context, reference, proposed, retained, validations, config):
    """Compare projections, reusing calendar validation; no new sports evaluator."""
    from app.domains.planning.contracts import context_fingerprint
    from app.domains.planning.calendar_coordination import generated_boundaries, checked_conflicts, validate_candidate_identity, session_references
    if (artifact.athlete_id,artifact.context_fingerprint)!=(context.request.athlete_id,context.fingerprint):
        raise ValueError("HORIZON_CONTEXT_MISMATCH")
    if tuple(reference)!=artifact.session_plan.weeks: raise ValueError("HORIZON_REFERENCE_NOT_EFFECTIVE")
    if not (len(reference)==len(proposed)==len(retained)==len(validations)): raise ValueError("HORIZON_LENGTH_MISMATCH")
    rows=[];phase_groups=defaultdict(list);covered=set()
    budgets={b.week_start:b for b in artifact.weekly_budget_plan.budgets}
    for i,(before,after,kept,v) in enumerate(zip(reference,proposed,retained,validations,strict=True)):
        dates={before.week_start+timedelta(days=j) for j in range((before.week_end-before.week_start).days+1)}
        if dates & covered: raise ValueError("OVERLAPPING_HORIZON_WEEKS")
        if i and before.week_start!=reference[i-1].week_end+timedelta(days=1): raise ValueError("HORIZON_GAP")
        covered.update(dates)
        if (v.athlete_id,v.context_fingerprint,v.week_start)!=(artifact.athlete_id,context.fingerprint,before.week_start):raise ValueError("FOREIGN_WEEK_VALIDATION")
        if v.reference_fingerprint!=context_fingerprint(before.model_dump(mode="json")) or v.candidate_fingerprint!=context_fingerprint(after.model_dump(mode="json")):
            raise ValueError("STALE_WEEK_VALIDATION")
        validate_candidate_identity(before,after);validate_candidate_identity(before,kept)
        a=week_features(before,context,config);b=week_features(after,context,config)
        # Calendars can remain sorted by date while different sessions swap days.
        # Bind dates to the existing occurrence references, not array positions.
        def placement(w):
            return tuple(sorted((ref,s.date) for ref,s in zip(session_references(w,context),w.sessions,strict=True)))
        changed=placement(before)!=placement(after)
        boundaries=generated_boundaries(before,reference,context)
        hard_before=checked_conflicts(before,context,config,boundaries)
        budget=budgets[before.week_start]
        row={"ordinal":i+1,"week_start":before.week_start.isoformat(),"phase":budget.dominant_phase.value,
            "phase_exposure":budget.model_dump(mode="json")["phase_exposure"],
            "deload":any(x.code=="DELOAD" or "DELOAD" in x.code for x in budget.adjustments),
            "goal_count":len(set(g for s in before.sessions for g in s.related_goal_ids)),
            "reference":a,"proposal":b,"dates_changed":changed,"session_content_and_fixed_equal":True,
            "representation_only":not changed and before!=after,"score_comparison":v.comparison,
            "score_before":[t.model_dump() for t in v.score_before],"score_after":[t.model_dump() for t in v.score_after],
            "hard_before":hard_before,"hard_after":v.hard_conflicts,"coverage":[c.model_dump(mode="json") for c in v.coverage],
            "fallback_required":v.fallback_required,"reasons":v.reasons,"search_limited":v.search_limited,
            "calendar_ready_for_scoped_review":v.ready_for_reconciliation_review,"activation_authorized":False,
            "retained_equals_reference":kept==before,
            "rule_backed_benefit":bool(set(hard_before)-set(v.hard_conflicts)) and not v.hard_conflicts,
            "load_estimate_proposal":"NO_CANDIDATE_WORKOUT_RECEIPT_NOT_INHERITED",
            "budget":str(budget.target_load) if budget.target_load is not None else None}
        rows.append(row);phase_groups[row["phase"]].append(row)
    if reference and (reference[0].week_start!=artifact.plan_start or reference[-1].week_end!=artifact.plan_end):raise ValueError("HORIZON_ENDPOINT_MISMATCH")
    phases={}
    for phase,group in sorted(phase_groups.items()):
        phases[phase]={"weeks":len(group),"deload_weeks":sum(r["deload"] for r in group),
            "comparisons":dict(Counter(r["score_comparison"] for r in group)),"changed_weeks":sum(r["dates_changed"] for r in group)}
        for route in ("reference","proposal"):
            phases[phase][route]={"frequency":dict(sum((Counter(r[route]["frequency"]) for r in group),Counter())),
                "minutes":sum(r[route]["minutes"] for r in group) if all(r[route]["minutes"] is not None for r in group) else None,
                **{k:sum(r[route][k] for r in group) for k in ("key","priority","long","recovery","strength","competition","double_days")}}
    return {"weeks":rows,"phases":phases,"context_fingerprint":context.fingerprint,
        "equivalent_input":True,"full_horizon":True,"activation_authorized":False,
        "comparisons":dict(Counter(r["score_comparison"] for r in rows)),
        "changed_weeks":sum(r["dates_changed"] for r in rows),"rule_backed_benefits":sum(r["rule_backed_benefit"] for r in rows),
        "candidate_horizon_ready":bool(rows) and all(v.ready_for_reconciliation_review for v in validations),
        "limitation":"Calendar review readiness is not whole planning/load eligibility; unknown candidate construction remains unknown."}


def worker(name):
    from scripts import audit_unified_planning_closure as previous
    from app.domains.planning import weekly_intent, weekly_distribution as wd, calendar_coordination as co, calendar_candidate_validation as cv
    from app.domains.planning import unified_evaluation as ue, intent_outcome as io, load_outcome as lo, unified_diagnostics as ud
    from app.domains.planning.preview import TrainingPlanPreviewArtifact
    from app.domains.planning.calendar_candidate_validation import CalendarHorizonValidation
    frames=[];generation=[];measurements=Measurements();originals=[]
    def install(module,name,label):
        original=getattr(module,name);originals.append((module,name,original));setattr(module,name,measurements.wrap(original,label));return original
    original_gen=install(weekly_intent,"build_session_plan_with_intent","instrumented_generation_inclusive")
    captured_gen=weekly_intent.build_session_plan_with_intent
    def capture_gen(*a,**kw):
        result=captured_gen(*a,**kw);generation.append((a,kw));return result
    weekly_intent.build_session_plan_with_intent=capture_gen
    install(wd,"_distribute_week",lambda a,k:"coordination_search" if k.get("_coordination") is not None else "seeds_pruning_search" if k.get("_evolution") is not None else "reference_distribution")
    install(co,"coordinate_week","coordination_repair");install(cv,"validate_calendar_candidate","candidate_validation")
    orig_observe=cv.observe_candidate_horizon
    originals.append((cv,"observe_candidate_horizon",orig_observe))
    def capture(*a,**kw):
        result=orig_observe(*a,**kw);frames.append(a);return result
    cv.observe_candidate_horizon=capture
    for module,func in ((ue,"assemble_week_evaluation"),(io,"reconcile_intent_outcome"),(lo,"reconcile_load"),(ud,"generate_unified_diagnostics")):
        install(module,func,module.__name__.rsplit(".",1)[-1])
    start=perf_counter();memory_before=rss()
    try:previous.worker(name)
    finally:
        for module,func,original in reversed(originals):setattr(module,func,original)
    artifact=TrainingPlanPreviewArtifact.model_validate_json((OUT/f"block4b5-{name}-artifact.json").read_bytes())
    selected=[f for f in frames if f[3].fingerprint==artifact.context_fingerprint]
    assert len(selected)==1,"FINAL_HORIZON_FRAME_NOT_UNIQUE"
    reference,proposed,retained,context,config,trace=selected[0]
    reports=[CalendarHorizonValidation.model_validate(r) for r in json.loads((OUT/"block6-5-replay"/f"{name}-validation.json").read_bytes())]
    bound=[r for r in reports if r.context_fingerprint==context.fingerprint]
    assert len(bound)==1
    comparison=compare_horizon(artifact,context,reference,proposed,retained,bound[0].weeks,config)
    assert not trace.candidate_horizon_accepted and all(r["retained_equals_reference"] for r in comparison["weeks"])
    # A separate observer-free generation on exactly the final planning snapshot.
    args,kwargs=next((a,k) for a,k in reversed(generation) if a[0].fingerprint==context.fingerprint)
    from app.domains.planning.intent_workouts import IntentWorkoutBuild
    from app.domains.planning.workout_builder import WorkoutBuilderConfig, build_structured_workout
    wc=WorkoutBuilderConfig(version="0.8F.9",algorithm_version="0.8F.9")
    content=IntentWorkoutBuild(context,wc)
    with measurements.measure("reference_generation_without_experimental_capture"):
        plan,_,structure=original_gen(*args,**{**kwargs,"workout_observer":content.prepare})
        drafts=content.finish(plan,structure) if structure is not None else tuple(build_structured_workout(context,s,wc) for w in plan.weeks for s in w.sessions)
    assert plan.model_dump_json()==artifact.session_plan.model_dump_json(),"CAPTURE_OFF_PLAN_CHANGED"
    assert tuple(d.model_dump_json() for d in drafts)==tuple(p.workout.model_dump_json() for p in artifact.sessions)
    # Bind existing 7.1-7.4 results; no fresh evaluation or candidate receipt.
    sources={suffix:json.loads((OUT/f"block7-{block}-{name}-{suffix}.json").read_bytes()) for block,suffix in ((1,"evaluations"),(2,"outcomes"),(3,"loads"),(4,"diagnostics"))}
    for i,row in enumerate(comparison["weeks"]):
        e,o,l,d=(sources[k]["effective"][i] for k in ("evaluations","outcomes","loads","diagnostics"))
        assert all(r["identity"]["context_fingerprint"]==context.fingerprint and r["identity"]["week_start"]==row["week_start"] for r in (e,o,l,d))
        row["unified_reference"]={"fingerprint":e["fingerprint"],"quantities":e["quantities"],"intent_comparisons":o["comparisons"],
            "session_states":dict(Counter(s["satisfaction"] for s in o["sessions"])),"unassigned":o["unassigned"],
            "load_measures":l["measures"],"load_comparisons":l["comparisons"],"relations":l["relations"],
            "notice_codes":dict(Counter(n["code"] for n in d["notices"])),"limitations":d["limitations"]}
    comparison["candidate_evaluations"]={k:v["candidates"] for k,v in sources.items()}
    comparison["context_snapshot"]=context.model_dump(mode="json")
    comparison["coordination_trace"]=trace.model_dump(mode="json")
    comparison["measurements"]={"samples":dict(measurements.samples),"summary":{k:summarize_samples(v) for k,v in measurements.samples.items()},
        "whole_worker_seconds":perf_counter()-start,"rss_before":memory_before,"rss_after":rss(),
        "environment":{"python":platform.python_version(),"platform":platform.system(),"machine":platform.machine()},
        "conditions":"Sequential scenario subprocess; may share CPU with regression. First call is cache-cold within process, not OS cold. Inclusive nested stages must not be added; exclusive values remove instrumented descendants. No production SLA."}
    (OUT/f"block8-1-{name}-horizon.json").write_text(json.dumps(comparison,indent=2),encoding="utf-8")


def synthetic_modalities():
    from tests.test_weekly_intent_shadow import profile_context
    from tests.test_structural_weekly_intent import inputs
    from app.domains.planning.contracts import context_fingerprint
    from app.domains.planning.weekly_intent import build_session_plan_with_intent
    from app.domains.planning.intent_workouts import IntentWorkoutBuild
    from app.domains.planning.workout_builder import WorkoutBuilderConfig
    from app.domains.planning.preview import build_preview_artifact
    from app.domains.planning import calendar_candidate_validation as cv
    modes={"triathlon":("swim","bike","run"),"duathlon":("run","bike","run"),"aquathlon":("swim","run"),
        "running":("run",),"cycling":("bike",),"swimming":("swim",)}
    rows=[]
    for mode,legs in modes.items():
        base=profile_context();g=base.goals[0];by_sport={s.sport:s for s in g.segments}
        event=base.request.start_date+timedelta(days=35)
        goal=g.model_copy(update={"category":mode,"event_date":event,"segments":tuple(by_sport[s].model_copy(update={"position":i+1}) for i,s in enumerate(legs))})
        ctx=base.model_copy(update={"goals":(goal,),"request":base.request.model_copy(update={"horizon_end_date":event+timedelta(days=7),"preferences":base.preferences})})
        ctx=ctx.model_copy(update={"fingerprint":context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))})
        season,budgets,cfg=inputs(ctx);wc=WorkoutBuilderConfig(version="test",algorithm_version="test")
        def build():
            content=IntentWorkoutBuild(ctx,wc)
            plan,shadow,structure=build_session_plan_with_intent(ctx,season,budgets,cfg,workout_observer=content.prepare,coherent_volume=True)
            drafts=content.finish(plan,structure);structure=content.annotate(structure)
            artifact=build_preview_artifact(athlete_id=ctx.request.athlete_id,timezone_name=ctx.request.timezone_name,context_fingerprint_value=ctx.fingerprint,
                season=season,budgets=budgets,session_plan=plan,goals=(goal,),workout_drafts=drafts,algorithm_version="test",configuration_version="test",structural_planning=structure)
            return artifact
        start=perf_counter();reference=build();reference_seconds=perf_counter()-start
        frames=[];original=cv.observe_candidate_horizon
        def remember(*a,**kw):
            original(*a,**kw);frames.append(a)
        cv.observe_candidate_horizon=remember
        try:
            start=perf_counter()
            with cv.capture_calendar_candidate_validation() as records:observed=build()
            observed_seconds=perf_counter()-start
        finally:cv.observe_candidate_horizon=original
        assert reference.model_dump_json()==observed.model_dump_json()
        assert len(frames)==len(records)==1
        a,b,kept,_,_,trace=frames[0]
        result=compare_horizon(reference,ctx,a,b,kept,records[0].weeks,cfg)
        rows.append({"mode":mode,"reference_seconds":reference_seconds,"observed_seconds":observed_seconds,
            "same_effective_bytes":True,"weeks":len(result["weeks"]),"phases":result["phases"],"comparison":result["comparisons"],
            "changed_weeks":result["changed_weeks"],"rule_backed_benefits":result["rule_backed_benefits"],
            "hard_before":sum(bool(w["hard_before"]) for w in result["weeks"]),"hard_after":sum(bool(w["hard_after"]) for w in result["weeks"]),
            "candidate_horizon_ready":result["candidate_horizon_ready"],"activation_authorized":False,
            "detail":result,"limitation":"Synthetic six-week fixture, not validation of all distances, history qualities or whole-season physiology"})
    (OUT/"block8-1-modalities.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
    print("Six synthetic modality horizons compared; identical effective outputs")


def phase_loads(rows):
    """Disjoint weekly projections only; never estimates a candidate workout."""
    result={}
    for phase in sorted({r["phase"] for r in rows}):
        group=[r for r in rows if r["phase"]==phase]
        def total(values):
            return str(sum((Decimal(v) for v in values),Decimal(0))) if all(v is not None for v in values) else None
        estimates=[next((m for m in r.get("unified_reference",{}).get("load_measures",[]) if m["subject"]=="week" and m["name"]=="estimated_assigned"),None) for r in group]
        result[phase]={"budget":total([r["budget"] for r in group]),
            "reference_assigned":total([r["reference"]["allocated_load"] for r in group]),
            "proposal_assigned":total([r["proposal"]["allocated_load"] for r in group]),
            "reference_estimated":total([m["value"] if m and m["coverage"]=="COMPLETE" else None for m in estimates]),
            "quality":sorted({m["quality"] for m in estimates if m and m["quality"] is not None}),
            "proposal_estimated":None,"proposal_estimate_reason":"NO_INDEPENDENT_CANDIDATE_WORKOUT_RECEIPTS",
            "unit":"existing_load_units","scope":"Disjoint weeks within this scenario only, not summed across scenarios"}
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--worker",choices=SCENARIOS);parser.add_argument("--synthetic",action="store_true");parser.add_argument("--summarize",action="store_true");args=parser.parse_args()
    assert not (ROOT/".git").exists(),"USE_AN_ISOLATED_COPY"
    if args.synthetic:synthetic_modalities();return
    if args.worker:worker(args.worker);return
    if not args.summarize:
        for name in SCENARIOS:subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker",name],cwd=ROOT/"backend",check=True)
    scenarios={}
    for name in SCENARIOS:
        row=json.loads((OUT/f"block8-1-{name}-horizon.json").read_bytes())
        row["phase_load_projection"]=phase_loads(row["weeks"])
        (OUT/f"block8-1-{name}-horizon.json").write_text(json.dumps(row,indent=2),encoding="utf-8")
        scenarios[name]={"weeks":len(row["weeks"]),"phases":row["phases"],"comparison":row["comparisons"],"changed_weeks":row["changed_weeks"],
            "phase_load_projection":row["phase_load_projection"],
            "rule_backed_benefits":row["rule_backed_benefits"],"ready":row["candidate_horizon_ready"],"performance":row["measurements"]}
    assert sum(r["weeks"] for r in scenarios.values())==239
    result={"scenarios":scenarios,"activation_authorized":False,"new_domain_components":0,"database_reads":0,"real_data_writes":0,"acceptances":0}
    (OUT/"block8-1-comparison.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("Five full-horizon comparisons passed; 239 weeks; no activation; effective outputs unchanged")


if __name__=="__main__":main()
