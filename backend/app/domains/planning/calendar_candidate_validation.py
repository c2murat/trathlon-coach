"""Read-only calendar validation for reconciliation review, never activation."""
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from app.domains.planning.contracts import FrozenModel, context_fingerprint
from app.domains.planning.calendar_search_context import SCORE_POLICY, score_term_names
from app.domains.planning.calendar_search_diagnostics import SearchScoreTerm
from app.domains.planning.calendar_coordination import (
    BoundarySnapshot, LONG_TYPES, _SearchScope, boundary_pair, checked_conflicts,
    generated_boundaries, session_references, validate_candidate_identity,
)
from app.domains.planning.session_compatibility import explicit_doubles, pair_cost

VERSION="0.8G.2E.1-calendar-candidate-validation-6.5"


class BoundaryRuleCoverage(FrozenModel):
    boundary: BoundarySnapshot
    required_rules: tuple[str, ...]
    required_dates: tuple[date, ...]
    outside_snapshot_dates: tuple[date, ...]
    sufficiency: Literal["SUFFICIENT_FOR_CHECKED_RULES", "INSUFFICIENT", "NOT_REQUIRED"]


class CalendarCandidateValidation(FrozenModel):
    version: str = VERSION
    athlete_id: UUID
    context_fingerprint: str
    week_start: date
    reference_fingerprint: str
    candidate_fingerprint: str
    integrity_issues: tuple[str, ...]
    hard_conflicts: tuple[str, ...]
    not_evaluable: tuple[str, ...]
    coverage: tuple[BoundaryRuleCoverage, ...]
    score_policy: str = SCORE_POLICY+"/fixed-boundary-6.4"
    score_before: tuple[SearchScoreTerm, ...]
    score_after: tuple[SearchScoreTerm, ...]
    tie_before: tuple[date, ...]
    tie_after: tuple[date, ...]
    comparison: Literal["BETTER", "EQUAL", "WORSE", "NOT_COMPARABLE"]
    comparison_scope: Literal["COMPLETE_FOR_CHECKED_RULES", "KNOWN_ROWS_ONLY"]
    ready_for_reconciliation_review: bool
    fallback_required: bool
    reasons: tuple[str, ...]
    search_limited: bool
    search_evidence: Literal["PROVIDED", "SUPPLIED_CANDIDATE_NO_SEARCH_CLAIM"]
    activation_authorized: Literal[False] = False
    global_optimality: Literal["NOT_CLAIMED"] = "NOT_CLAIMED"
    planning_intent_and_load: Literal["NOT_RECONCILED_STAGE_7"] = "NOT_RECONCILED_STAGE_7"


class CalendarHorizonValidation(FrozenModel):
    version: str = VERSION
    athlete_id: UUID
    context_fingerprint: str
    coordination_trace_fingerprint: str
    weeks: tuple[CalendarCandidateValidation, ...]
    candidate_calendar_ready_for_reconciliation_review: bool
    protected_6_4_horizon_accepted: bool
    protected_6_4_fallback: str | None
    activation_authorized: Literal[False] = False
    planning_intent_and_load: Literal["NOT_RECONCILED_STAGE_7"] = "NOT_RECONCILED_STAGE_7"


_observer=ContextVar("calendar_candidate_validation_observer",default=None)


@contextmanager
def capture_calendar_candidate_validation():
    from app.domains.planning.calendar_coordination import _observer as coordination_observer, capture_calendar_coordination
    rows=[];token=_observer.set(rows.append)
    # Do not replace an existing 6.4 consumer or alter its report stream.
    scope=capture_calendar_coordination() if coordination_observer.get() is None else nullcontext()
    try:
        with scope:yield rows
    finally:_observer.reset(token)


def relevant_coverage(reference, candidate, context, config, boundaries):
    required={"left":{},"right":{}}
    length=(reference.week_end-reference.week_start).days+1
    for week in (reference,candidate):
        for session in week.sessions:
            radii=[]
            if session.session_type.value in LONG_TYPES:
                radii.append(("SAME_LONG_SPACING",max(0,config.minimum_same_long_spacing_days-1)))
            if session.flexible and session.discipline!="competition":
                radii.append(("MOVABLE_ANCHOR_SOFT_COSTS",max(1,length-1,config.minimum_gap_between_key_sessions_days-1 if session.key_session else 0)))
            for rule,radius in radii:
                for offset in range(-radius,radius+1):
                    day=session.date+timedelta(days=offset)
                    side="left" if day<reference.week_start else "right" if day>reference.week_end else None
                    if side:required[side].setdefault(rule,set()).add(day)
    rows=[]
    for side,b in zip(("left","right"),boundaries,strict=True):
        rules=required[side];dates=tuple(sorted(set().union(*rules.values()))) if rules else ()
        outside=tuple(d for d in dates if not b.start<=d<=b.end)
        sufficient=b.coverage in {"KNOWN_SESSIONS","KNOWN_EMPTY"} and not outside
        rows.append(BoundaryRuleCoverage(boundary=b,required_rules=tuple(sorted(rules)),required_dates=dates,
            outside_snapshot_dates=outside,sufficiency="NOT_REQUIRED" if not dates else "SUFFICIENT_FOR_CHECKED_RULES" if sufficient else "INSUFFICIENT"))
    return tuple(rows)


def _anchor(session):
    value=session.placement.context.get("original_date")
    if session.placement.code=="WEEKLY_STRUCTURAL_DISTRIBUTION" and isinstance(value,str) and session.placement.context.get("distributed_date")==session.date.isoformat():
        return date.fromisoformat(value)
    return session.date


def _scores(reference,candidate,context,config,boundaries):
    from app.domains.planning.weekly_distribution import _score_dates
    movable=tuple(s for s in reference.sessions if s.flexible and s.discipline!="competition")
    target=dict(zip(session_references(candidate,context),candidate.sessions))
    indexed=dict(zip(session_references(reference,context),reference.sessions))
    selected=[(ref,s) for ref,s in indexed.items() if s.flexible and s.discipline!="competition"]
    before=tuple(s.date for _,s in selected);after=tuple(target[ref].date for ref,_ in selected)
    if any(_anchor(s)!=_anchor(target[ref]) for ref,s in selected):
        raise ValueError("WORKOUT_CONTENT_ANCHOR_CHANGED")
    days=tuple(reference.week_start+timedelta(days=i) for i in range((reference.week_end-reference.week_start).days+1))
    pairing=tuple(tuple(pair_cost(a,b,context) for b in movable) for a in movable) if explicit_doubles(context) else ()
    def preferred(s):
        return context.preferences.preferred_long_run_day if s.session_type.value=="RUN_LONG" else context.preferences.preferred_long_bike_day if s.session_type.value=="BIKE_LONG" else None
    scope=_SearchScope(reference,context,config,boundaries)
    kwargs=dict(movable=movable,context=context,config=config,days=days,pairing=pairing,
        primary_rest={g.event_date-timedelta(days=1) for g in context.goals if g.priority=="A"},
        compatible_doubles=explicit_doubles(context),explicit_preferences=context.preferences.target_sessions_per_week is not None,preferred=preferred,_coordination=scope)
    return _score_dates(before,**kwargs),_score_dates(after,**kwargs)


def validate_calendar_candidate(reference,candidate,context,config,*,boundaries=(),search=None):
    scopes=boundary_pair(reference,context,boundaries)
    goals={g.competition_goal_id for g in context.goals}
    if any(set(s.related_goal_ids)-goals for w in (reference,candidate) for s in w.sessions) or any(set(s.related_goal_ids)-goals for b in scopes for s in b.sessions):
        raise ValueError("CANDIDATE_OR_NEIGHBOR_GOAL_OUTSIDE_CONTEXT")
    integrity=[]
    try:validate_candidate_identity(reference,candidate)
    except ValueError as error:integrity.append(str(error))
    coverage=relevant_coverage(reference,candidate,context,config,scopes)
    unknown=[]
    if any(c.sufficiency=="INSUFFICIENT" for c in coverage):unknown.append("RELEVANT_BOUNDARY_COVERAGE_INSUFFICIENT")
    if any(s.discipline!="competition" and s.target_duration_minutes is None for s in candidate.sessions):unknown.append("CANDIDATE_DURATION_UNKNOWN")
    if any(s.discipline=="competition" and not s.related_goal_ids for s in candidate.sessions):unknown.append("COMPETITION_MARKER_UNKNOWN")
    hard=checked_conflicts(candidate,context,config,scopes)
    before=after=();comparison="NOT_COMPARABLE"
    if not integrity:
        try:
            before,after=_scores(reference,candidate,context,config,scopes)
            comparison="BETTER" if after<before else "WORSE" if after>before else "EQUAL"
        except (ValueError,KeyError) as error:integrity.append(str(error))
    limited=bool(search is not None and search.limit_cutoffs)
    reasons=list(integrity)+list(hard)+unknown
    if limited:reasons.append("SEARCH_LIMIT_FALLBACK_RETAINED")
    if search is not None and search.outcome!="WITNESS_IN_CHECKED_MODEL":reasons.append("SEARCH_DID_NOT_PRODUCE_WITNESS")
    if comparison=="WORSE":reasons.append("WORSE_SCORE_NOT_READY")
    if comparison=="NOT_COMPARABLE":reasons.append("SCORE_NOT_COMPARABLE")
    ready=not reasons
    names=score_term_names(context)
    return CalendarCandidateValidation(athlete_id=context.request.athlete_id,context_fingerprint=context.fingerprint,week_start=reference.week_start,
        reference_fingerprint=context_fingerprint(reference.model_dump(mode="json")),candidate_fingerprint=context_fingerprint(candidate.model_dump(mode="json")),
        integrity_issues=tuple(integrity),hard_conflicts=hard,not_evaluable=tuple(unknown),coverage=coverage,
        score_before=tuple(SearchScoreTerm(name=k,value=v) for k,v in zip(names,before[:-1],strict=True)) if before else (),
        score_after=tuple(SearchScoreTerm(name=k,value=v) for k,v in zip(names,after[:-1],strict=True)) if after else (),
        tie_before=before[-1] if before else (),tie_after=after[-1] if after else (),comparison=comparison,
        comparison_scope="KNOWN_ROWS_ONLY" if unknown else "COMPLETE_FOR_CHECKED_RULES",ready_for_reconciliation_review=ready,
        fallback_required=not ready,reasons=tuple(reasons),search_limited=limited,search_evidence="PROVIDED" if search is not None else "SUPPLIED_CANDIDATE_NO_SEARCH_CLAIM")


def observe_candidate_horizon(reference,proposals,retained,context,config,coordination):
    observer=_observer.get()
    if observer is None:return
    if len(reference)!=len(proposals) or len(reference)!=len(coordination.weeks):raise ValueError("HORIZON_REFERENCE_PARTITION")
    if any(trace.input_context.input_week_fingerprint!=context_fingerprint(w.model_dump(mode="json")) for w,trace in zip(reference,coordination.weeks,strict=True)):
        raise ValueError("COORDINATION_TRACE_INPUT_MISMATCH")
    rows=tuple(validate_calendar_candidate(a,b,context,config,boundaries=generated_boundaries(a,proposals,context),search=trace.search)
        for a,b,trace in zip(reference,proposals,coordination.weeks,strict=True))
    observer(CalendarHorizonValidation(athlete_id=context.request.athlete_id,context_fingerprint=context.fingerprint,
        coordination_trace_fingerprint=context_fingerprint(coordination.model_dump(mode="json")),weeks=rows,
        candidate_calendar_ready_for_reconciliation_review=bool(rows) and all(r.ready_for_reconciliation_review for r in rows),
        protected_6_4_horizon_accepted=coordination.candidate_horizon_accepted,protected_6_4_fallback=coordination.fallback))
