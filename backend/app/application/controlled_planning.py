"""Opt-in selection for a new preview. Never alter another preview or a plan."""
from collections import Counter
from datetime import date
import logging

from app.domains.planning.contracts import context_fingerprint
from app.domains.planning.distribution_review import Brick
from app.domains.planning.engine_choice import EngineReceipt, verify_receipt
from app.domains.planning.preview import build_preview_artifact
from app.domains.planning.recovery import protect
from app.domains.planning.session_planning import validate_session_plan
from app.domains.planning.weekly_distribution import refresh_explicit_date_warnings
from app.domains.planning.weekly_intent import (
    compare_weekly_intent, prescriptions_by_intent, structural_week_result,
)
from app.domains.planning.workout_builder import build_structured_workout
from app.application.preview_evaluation import capture_distribution

logger = logging.getLogger(__name__)


def modes(settings):
    if not settings.planning_selection_enabled:
        return ()
    if not settings.planning_v5_enabled:
        return ("classic",)
    if not settings.planning_optimization_enabled:
        return ("classic","v5")
    return ("classic","v5","optimized")


def rolling_peak(report, field):
    """Three consecutive days, including Sunday/Monday boundaries."""
    daily = Counter()
    for row in report.values():
        for item in row["items"]:
            if item["kind"] != "competition":
                daily[date.fromisoformat(item[field]).toordinal()] += item["minutes"] or 0
    return max((daily[d]+daily[d+1]+daily[d+2] for d in daily), default=0)


def eligibility(report):
    """The proposed horizon is indivisible. Unknown relevant evidence is a veto."""
    reasons = set()
    if rolling_peak(report,"day") > rolling_peak(report,"original"):
        reasons.add("CONCENTRATION")
    benefit = False
    for row in report.values():
        affected = row["brick"] or any(i["original"] != i["day"] for i in row["items"])
        reasons.update(row["hard"] + row["integrity"])
        # An empty edge may require no outside dates under 6.5. Never move it.
        for reason in row["reasons"]:
            if not affected and reason in {"ADJACENT_COVERAGE_INCOMPLETE","REPAIR_NOT_RETAINED"}:
                continue
            reasons.add(reason)
        # Candidate construction and load are independently checked in materialize.
        required = {"intended_frequency", "assigned_frequency", "assigned_duration", "assigned_load"}
        if not row["evaluation"] or required.intersection(row["evaluation"]["missing"]):
            reasons.add("NO_UNIFIED_EVALUATION")
        if row["after"] > row["before"] or any(a>b for a,b in zip(row["cross_after"],row["cross_before"],strict=True)):
            reasons.add("INTENSITY_INCREASE")
        if len(row["coverage"]) != 2 or affected and any(side not in {"KNOWN_EMPTY","KNOWN_SESSIONS"} for side in row["coverage"]):
            reasons.add("RELEVANT_BOUNDARY_COVERAGE_INSUFFICIENT")
        items = [i for i in row["items"] if i["kind"]!="competition"]
        if any(i["missed_rest"] for i in items):
            reasons.add("REST_DAY")
        def concentration(key):
            totals = Counter()
            for item in items:
                totals[item[key]] += item["minutes"] or 0
            return max(totals.values(), default=0), len(items)-len(totals)
        if any(a>b for a,b in zip(concentration("day"),concentration("original"))):
            reasons.add("CONCENTRATION")
        if row["brick"]:
            brick = Brick.model_validate(row["brick"])
            if brick.allocated is None or len({p.role for p in brick.components})!=brick.sessions:
                reasons.add("BRICK_ACCOUNTING")
        benefit |= row["after"] < row["before"] or bool(row["brick"])
    if not benefit:
        reasons.add("NO_SPECIFIC_BENEFIT")
    return tuple(sorted(reasons))


def assemble(base, receipt, plan, structure, drafts):
    result = build_preview_artifact(athlete_id=base.athlete_id,timezone_name=base.timezone_name,
        context_fingerprint_value=base.context_fingerprint,season=base.season_structure,
        budgets=base.weekly_budget_plan,session_plan=plan,goals=base.goals,workout_drafts=drafts,
        algorithm_version=base.algorithm_version,configuration_version=base.configuration_version,
        structural_planning=structure,engine=receipt)
    verify_receipt(result)
    return result


def materialize(base, ctx, cfg, shadow, content, candidates, receipt):
    weeks = tuple(refresh_explicit_date_warnings(w,ctx,cfg) for w in candidates)
    warnings = {(w.code,str(w.context)):w for week in weeks for w in week.warnings}
    plan = base.session_plan.model_copy(update=dict(weeks=weeks,
        warnings=tuple(warnings[k] for k in sorted(warnings)),
        fingerprint=context_fingerprint(dict(reference=base.session_plan.fingerprint,weeks=weeks,engine=receipt))))
    if validate_session_plan(plan,ctx,base.season_structure,base.weekly_budget_plan,protect(ctx,base.season_structure,cfg)):
        raise ValueError("INVALID_SESSION_PLAN")
    structures, observations, drafts = [], [], []
    for old,new,row,observed in zip(base.session_plan.weeks,weeks,base.structural_planning.weeks,shadow.weeks,strict=True):
        if row.unplaced:
            raise ValueError("UNPLACED_INTENT")
        intent = row.intent
        previous = prescriptions_by_intent(intent,old)
        placed = prescriptions_by_intent(intent,new)
        if previous.keys()!=placed.keys():
            raise ValueError("INTENT_MISMATCH")
        for key,s in placed.items():
            if s.model_dump(exclude={"date","placement"})!=previous[key].model_dump(exclude={"date","placement"}):
                raise ValueError("INTENT_CONTENT_MISMATCH")
        keys = {id(s):k for k,s in placed.items()}
        for s in new.sessions:
            if s.discipline=="competition":
                drafts.append(build_structured_workout(ctx,s,content.config))
                continue
            key = keys[id(s)]
            draft = build_structured_workout(ctx,s,content.configs[key])
            if not draft.buildable or draft.model_dump(exclude={"fingerprint"}) != content.drafts[key].model_dump(exclude={"fingerprint"}):
                raise ValueError("WORKOUT_MISMATCH")
            drafts.append(draft)
        structures.append(structural_week_result(intent,new,{}))
        observations.append(observed.model_copy(update={"comparison":compare_weekly_intent(intent,new)}))
    structure = content.annotate(base.structural_planning.model_copy(update={"weeks":tuple(structures)}))
    result = assemble(base,receipt,plan,structure,tuple(drafts))
    for before,after in zip(base.load_reconciliation.weeks,result.load_reconciliation.weeks,strict=True):
        if after.sessions and (after.coverage!="COMPLETE" or after.prescribed_estimated_total is None
                or after.acceptance_blocked or after.prescribed_estimated_total!=before.prescribed_estimated_total
                or after.allocated_total!=before.allocated_total or after.quality!=before.quality):
            raise ValueError("LOAD_EVIDENCE")
    return result,shadow.model_copy(update={"weeks":tuple(observations),"plan_fingerprint":plan.fingerprint})


def select_engine(base, ctx, cfg, shadow, content, choice):
    common = dict(choice=choice, preferences=ctx.preferences,baseline=base.fingerprint,
                  volume="LEGACY" if choice.mode=="classic" else "HYBRID_VOLUME_V5")
    report, reasons = {}, ()
    if choice.mode=="optimized":
        try:
            candidates = []
            report = capture_distribution(base,ctx,cfg,shadow,{},candidates=candidates)["distribution"]
            reasons = eligibility(report)
            if set(report) != {str(w.week_start) for w in base.session_plan.weeks}:
                reasons = ("INCOMPLETE_HORIZON",)
            if not reasons:
                from app.domains.planning.distribution_review import review
                repeated = review(base,ctx,cfg)
                if [(r["items"],r["brick"]) for r in repeated.values()] != [
                    (r["items"],r["brick"]) for r in report.values()
                ]:
                    reasons = ("UNSTABLE_CALENDAR",)
                else:
                    receipt = EngineReceipt(**common,effective="optimized",comparison=report,
                        bricks=tuple(Brick.model_validate(r["brick"]) for r in report.values() if r["brick"]))
                    return materialize(base,ctx,cfg,shadow,content,candidates,receipt)
        except Exception as error:
            logger.warning("controlled_calendar_fallback type=%s",type(error).__name__)
            reasons = ("VALIDATION_INCOMPLETE",)
    receipt = EngineReceipt(**common,effective="classic" if choice.mode=="classic" else "v5",
                            reasons=reasons,comparison=report)
    return assemble(base,receipt,base.session_plan,base.structural_planning,
                    tuple(pair.workout for pair in base.sessions)),shadow
