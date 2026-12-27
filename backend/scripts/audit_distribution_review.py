"""Offline V5 paired replay. Synthetic inputs only, no application storage."""
from collections import Counter
from datetime import timedelta
import json
from time import perf_counter

from app.application.preview_evaluation import capture_distribution, capture_preview_evidence
from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.hybrid_volume import HybridVolumeConfig, summarize_history
from app.domains.planning.multi_volume import with_horizons
from scripts.audit_full_horizon import rss
from scripts.compare_hybrid_volume import describe
from tests.test_hybrid_volume import compare_input, inputs, scenario
from tests.test_weekly_intent_shadow import profile_context

MODES = {
    "triathlon": ("swim","bike","run"), "duathlon": ("run","bike","run"),
    "aquathlon": ("swim","run"), "running": ("run",),
    "cycling": ("bike",), "swimming": ("swim",),
}


def synthetic(mode):
    base = profile_context()
    goal = base.goals[0]
    by_sport = {leg.sport:leg for leg in goal.segments}
    event = base.request.start_date + timedelta(days=35)
    segments = tuple(by_sport[s].model_copy(update={"position":i})
                     for i,s in enumerate(MODES[mode],1))
    goal = goal.model_copy(update={"category":mode,"event_date":event,"segments":segments})
    request = base.request.model_copy(update={"horizon_end_date":event+timedelta(days=7),
                                               "preferences":base.preferences})
    ctx = base.model_copy(update={"goals":(goal,), "request":request})
    ctx = ctx.model_copy(update={"fingerprint":context_fingerprint(ctx.model_dump(exclude={"fingerprint"}))})
    src, history = scenario()
    for row in history:
        row.local_date += request.planning_date - src.request.planning_date
    return ctx, history


def measure(ctx, config, artifact, shadow, drafts):
    original = artifact.model_dump_json()
    data = capture_preview_evidence(artifact, shadow, drafts, policy=config.policy)
    start = perf_counter()
    report = capture_distribution(artifact, ctx, config, shadow, data)["distribution"]
    elapsed = perf_counter()-start
    assert artifact.model_dump_json()==original
    minutes = [Counter(), Counter()]
    counts = [Counter(), Counter()]
    peak_week = 0
    for week in artifact.session_plan.weeks:
        row = report[str(week.week_start)]
        assert not row["activation_authorized"] and not row["evaluation"]["activation_authorized"]
        assert not row["hard"] and not row["integrity"] and "RECOVERY" not in row["reasons"]
        assert Counter(s.session_type.value for s in week.sessions)==Counter(i["role"] for i in row["items"])
        assert all(a<=b for a,b in zip(row["cross_after"],row["cross_before"]))
        for index, field in enumerate(("original","day")):
            for item in row["items"]:
                if item["kind"]!="competition":
                    minutes[index][item[field]] += item["minutes"]
                    counts[index][item[field]] += 1
        peak_week = max(peak_week,sum(i["minutes"] or 0 for i in row["items"]))
    loads = artifact.load_reconciliation.weeks
    work = sum((step["seconds"] or 0)*step["repeats"] for p in artifact.sessions if p.workout.definition
               for step in describe(p.workout.definition.steps) if step["phase"]=="work")
    return dict(weeks=len(report), conflicts=[sum(r[k] for r in report.values()) for k in ("before","after")],
        peak_day=[max(d.values(),default=0) for d in minutes], peak_week=peak_week,
        doubles=[sum(n==2 for n in d.values()) for d in counts],
        bricks=sum(bool(r["brick"]) for r in report.values()),
        assigned_minutes=sum(minutes[0].values()), work_seconds_v5=work,
        unplaced_v5=sum(len(w.unplaced) for w in artifact.structural_planning.weeks),
        estimated_v5=sum(w.prescribed_estimated_total or 0 for w in loads),
        quality_v5=Counter(w.quality for w in loads), estimated_candidate=None,
        coverage=Counter(c for r in report.values() for c in r["coverage"]),
        fallback=Counter(code for r in report.values() for code in r["reasons"]),
        seconds=round(elapsed,3), memory=rss())


if __name__=="__main__":
    for mode in MODES:
        ctx, history = synthetic(mode)
        day = ctx.request.planning_date
        config = HybridVolumeConfig(**inputs(ctx)[2].model_dump(), athlete_id=ctx.request.athlete_id,
            as_of=day, profiles=summarize_history(history,day))
        config = with_horizons(config,history,recovery=True)
        print(mode,json.dumps(measure(ctx,config,*compare_input(ctx,history,recovery=True)),default=str),flush=True)
