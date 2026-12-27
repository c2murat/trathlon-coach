"""Opt-in fixed/boundary coordination of a scoped generated calendar, not real activity."""
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from pydantic import model_validator
from app.domains.planning.contracts import FrozenModel, context_fingerprint
from app.domains.planning.calendar_search_context import CalendarConstraintContext, Count, build_calendar_constraint_context, score_term_names
from app.domains.planning.calendar_search_diagnostics import CalendarSearchDiagnostics, SearchCount, SearchScoreTerm
from app.domains.planning.session_compatibility import daily_capacity, explicit_doubles, pair_cost
from app.domains.planning.session_planning import SessionPrescription

VERSION = "0.8G.2E.1-calendar-coordination-6.4"
LONG_TYPES = {"RUN_LONG", "BIKE_LONG"}


class BoundarySnapshot(FrozenModel):
    athlete_id: UUID
    context_fingerprint: str
    start: date
    end: date
    coverage: Literal["KNOWN_SESSIONS", "KNOWN_EMPTY", "PARTIAL", "UNKNOWN"]
    source: Literal["DECLARED_PLANNING_SNAPSHOT", "GENERATED_FINAL_PLACED_CALENDAR"]
    sessions: tuple[SessionPrescription, ...] = ()
    references: tuple[str, ...] = ()

    @model_validator(mode="after")
    def scoped_rows(self):
        if self.end < self.start or (self.end-self.start).days != 6:
            raise ValueError("BOUNDARY_REQUIRES_SEVEN_DAY_SCOPE")
        if len(self.sessions) != len(self.references) or len(set(self.references)) != len(self.references):
            raise ValueError("BOUNDARY_REFERENCE_PARTITION")
        if any(not self.start <= s.date <= self.end for s in self.sessions):
            raise ValueError("BOUNDARY_SESSION_OUTSIDE_SCOPE")
        if self.coverage in {"KNOWN_EMPTY", "UNKNOWN"} and self.sessions:
            raise ValueError("EMPTY_OR_UNKNOWN_BOUNDARY_HAS_ROWS")
        if self.coverage == "KNOWN_SESSIONS" and not self.sessions:
            raise ValueError("KNOWN_SESSIONS_REQUIRES_ROWS")
        return self


class FixedEvidence(FrozenModel):
    input_index: Count
    reference: str
    day: date
    reason: Literal["COMPETITION", "EXPLICIT_FLEXIBLE_FALSE"]
    known_minutes: Count | None
    source: Literal["SessionPrescription"] = "SessionPrescription"


class ResidualDay(FrozenModel):
    day: date
    fixed_count: Count
    known_fixed_minutes: Count
    unknown_fixed_durations: Count
    remaining_minutes: Count | None
    remaining_sessions: Count | None
    state: Literal["KNOWN_FOR_INPUT", "INDETERMINATE", "CONFLICT", "EVENT_EXCLUSIVE"]


class CoordinationResult(FrozenModel):
    version: str = VERSION
    mode: Literal["SHADOW_NO_CALENDAR_EFFECT"] = "SHADOW_NO_CALENDAR_EFFECT"
    input_context: CalendarConstraintContext
    boundaries: tuple[BoundarySnapshot, ...]
    fixed: tuple[FixedEvidence, ...]
    occupancy: tuple[ResidualDay, ...]
    before_conflicts: tuple[str, ...]
    after_conflicts: tuple[str, ...]
    not_evaluable: tuple[str, ...]
    search: CalendarSearchDiagnostics | None
    before_scoped_score: tuple[SearchScoreTerm, ...] = ()
    safe_prunes: tuple[SearchCount, ...] = ()
    session_references: tuple[str, ...]
    input_dates: tuple[date, ...]
    proposed_dates: tuple[date, ...] = ()
    status: Literal["VALID_IN_SCOPED_MODEL", "INDETERMINATE", "FIXED_CONFLICT", "INPUT_CONFLICT", "NO_WITNESS_IN_CHECKED_MODEL", "LIMIT_NO_WITNESS"]
    repair_accepted: bool = False
    optimality: Literal["NOT_CLAIMED"] = "NOT_CLAIMED"
    global_feasibility: Literal["NOT_EVALUATED"] = "NOT_EVALUATED"
    intent_scope: Literal["PLACED_INPUT_ONLY_UNPLACED_INTENTS_NOT_RECOVERED"] = "PLACED_INPUT_ONLY_UNPLACED_INTENTS_NOT_RECOVERED"

    @model_validator(mode="after")
    def evidence_binding(self):
        n=self.input_context.session_count
        if len(self.session_references)!=n or len(set(self.session_references))!=n or len(self.input_dates)!=n or len(self.proposed_dates)!=n:
            raise ValueError("COORDINATION_REFERENCE_PARTITION")
        if tuple(f.input_index for f in self.fixed)!=self.input_context.fixed_indices:
            raise ValueError("COORDINATION_FIXED_PARTITION")
        for fixed in self.fixed:
            if fixed.reference!=self.session_references[fixed.input_index] or fixed.day!=self.proposed_dates[fixed.input_index]:
                raise ValueError("COORDINATION_FIXED_IDENTITY_CHANGED")
        if self.repair_accepted and (self.status!="VALID_IN_SCOPED_MODEL" or self.after_conflicts or self.not_evaluable):
            raise ValueError("UNCERTIFIED_COORDINATION_ACCEPTANCE")
        return self


class HorizonCoordinationReport(FrozenModel):
    version: str = VERSION
    athlete_id: UUID
    context_fingerprint: str
    weeks: tuple[CoordinationResult, ...]
    repair_passes: Literal[1] = 1
    input_conflicts: tuple[str, ...]
    final_conflicts: tuple[str, ...]
    candidate_horizon_accepted: bool
    fallback: str | None


_observer = ContextVar("calendar_coordination_observer", default=None)


@contextmanager
def capture_calendar_coordination():
    records = []
    token = _observer.set(records.append)
    try:
        yield records
    finally:
        _observer.reset(token)


def boundary_pair(week, context, supplied=()):
    expected = ((week.week_start-timedelta(days=7), week.week_start-timedelta(days=1)),
                (week.week_end+timedelta(days=1), week.week_end+timedelta(days=7)))
    result = []
    for start, end in expected:
        matches = [b for b in supplied if (b.start,b.end) == (start,end)]
        if len(matches) > 1:
            raise ValueError("DUPLICATE_BOUNDARY_SCOPE")
        b = matches[0] if matches else BoundarySnapshot(athlete_id=context.request.athlete_id,
            context_fingerprint=context.fingerprint,start=start,end=end,coverage="UNKNOWN",source="DECLARED_PLANNING_SNAPSHOT")
        if b.athlete_id != context.request.athlete_id or b.context_fingerprint != context.fingerprint:
            raise ValueError("BOUNDARY_ATHLETE_OR_CONTEXT_MISMATCH")
        result.append(b)
    if len(supplied) != sum(bool([b for b in supplied if (b.start,b.end)==e]) for e in expected):
        raise ValueError("BOUNDARY_NOT_ADJACENT_TO_WEEK")
    refs=[ref for b in result for ref in b.references]
    if len(refs)!=len(set(refs)):
        raise ValueError("DUPLICATE_BOUNDARY_IDENTITY")
    return tuple(result)


def _fixed(week):
    return tuple(s for s in week.sessions if not s.flexible or s.discipline == "competition")


def session_references(week, context):
    occurrences=Counter();result=[]
    for s in week.sessions:
        excluded={"date","placement"} if s.flexible and s.discipline!="competition" else set()
        key=f"{context.fingerprint}:{week.week_start}:{context_fingerprint(s.model_dump(mode='json',exclude=excluded))}"
        result.append(f"{key}:{occurrences[key]}");occurrences[key]+=1
    return tuple(result)


def checked_conflicts(week, context, config, boundaries, *, fixed_only=False):
    sessions = _fixed(week) if fixed_only else week.sessions
    slots={s.weekday:s for s in context.preferences.availability_slots};events={g.event_date for g in context.goals}
    fixed=_fixed(week);neighbors=tuple(s for b in boundaries for s in b.sessions)
    issues=set()
    if len(sessions)>context.preferences.max_sessions_per_week:issues.add("WEEKLY_SESSION_LIMIT")
    for s in sessions:
        if not week.week_start <= s.date <= week.week_end:issues.add("INPUT_DATE_OUTSIDE_WEEK")
        if s.discipline == "strength" and any(0 < (e-s.date).days <= 2 for e in events):issues.add("PRE_EVENT_STRENGTH")
        if s.discipline != "competition" and s.date in events:issues.add("EVENT_EXCLUSIVE")
        if s.discipline=="competition" and s.related_goal_ids and not any(g.competition_goal_id in s.related_goal_ids and g.event_date==s.date for g in context.goals):issues.add("COMPETITION_DATE_MISMATCH")
        anchors=neighbors+tuple(t for t in fixed if t is not s)
        if s.session_type.value in LONG_TYPES and any(t.session_type==s.session_type and abs((s.date-t.date).days)<config.minimum_same_long_spacing_days for t in anchors):issues.add("SAME_LONG_SPACING")
    for day in {s.date for s in sessions}:
        group=[s for s in sessions if s.date==day];training=[s for s in group if s.discipline!="competition"];slot=slots.get(day.weekday())
        if training and (slot is None or slot.available_minutes<=0 or slot.max_sessions<=0):issues.add("TRAINING_SLOT_UNAVAILABLE")
        limit=min(context.preferences.max_sessions_per_day,slot.max_sessions) if slot else context.preferences.max_sessions_per_day
        if training and slot:limit=daily_capacity(context,slot,config)
        if len(group)>limit:issues.add("DAILY_SESSION_LIMIT")
        if slot and sum(s.target_duration_minutes for s in training if s.target_duration_minutes is not None)>slot.available_minutes:issues.add("DAILY_MINUTES")
        if any(s.discipline=="competition" for s in group) and len(group)>1:issues.add("EVENT_EXCLUSIVE")
        if explicit_doubles(context) and any(pair_cost(s,t,context) is None for i,s in enumerate(training) for t in training[:i]):issues.add("PAIR_INCOMPATIBLE")
    return tuple(sorted(issues))


class _SearchScope:
    """Validated input anchors reused by the existing kernel, never a solver."""
    def __init__(self, week, context, config, boundaries):
        self.fixed=tuple(s for s in _fixed(week) if s.discipline!="competition")
        self.anchors=self.fixed+tuple(s for b in boundaries for s in b.sessions if s.discipline!="competition")
        self.context=context;self.config=config
        self.before_score=None
        self.score_names=score_term_names(context)
        self._anchor_costs={}

    def additional_score(self, score, movable, dates, days):
        values=list(score[:-1])
        for i,(s,d) in enumerate(zip(movable,dates)):
            key=(i,d)
            if key not in self._anchor_costs:
                self._anchor_costs[key]=self._anchor_cost(s,d,days)
            for j,value in enumerate(self._anchor_costs[key]):values[j]+=value
        return tuple(values)+(score[-1],)

    def _anchor_cost(self,s,d,days):
        values=dict.fromkeys(self.score_names,0)
        for t in self.anchors:
            gap=abs((d-t.date).days);adjacent=gap<=1;same=s.session_type==t.session_type
            values["strength_adjacencies"]+=int(adjacent and s.discipline==t.discipline=="strength")
            values["same_type_adjacencies"]+=int(adjacent and same)
            values["long_adjacencies"]+=int(adjacent and s.session_type.value in LONG_TYPES and t.session_type.value in LONG_TYPES)
            values["key_spacing_conflicts"]+=int(s.key_session and t.key_session and gap<self.config.minimum_gap_between_key_sessions_days)
            values["sport_adjacencies"]+=int(adjacent and s.discipline==t.discipline)
            values["similar_adjacencies"]+=int(adjacent and s.purpose==t.purpose and s.intensity==t.intensity)
            if gap<len(days):
                values["concentration"]+=(len(days)-gap)**2
                values["same_type_spacing"]+=(len(days)-gap)**2 if same else 0
            if gap==0 and explicit_doubles(self.context):
                cost=pair_cost(s,t,self.context)
                values["pairing_cost"]+=cost if cost is not None else 100
                values["double_pairs"]+=1
        return tuple(values.values())


def coordinate_week(week, context, config, *, boundaries=(), candidate_rank=None):
    """Return a private candidate and evidence; caller must never publish it."""
    from app.domains.planning.weekly_distribution import _distribute_week
    goals={g.competition_goal_id for g in context.goals}
    if any(set(s.related_goal_ids)-goals for s in week.sessions):
        raise ValueError("SESSION_GOAL_OUTSIDE_PLANNING_CONTEXT")
    scope=boundary_pair(week,context,boundaries)
    if any(set(s.related_goal_ids)-goals for b in scope for s in b.sessions):
        raise ValueError("NEIGHBOR_GOAL_OUTSIDE_PLANNING_CONTEXT")
    info=build_calendar_constraint_context(week,context,config)
    references=session_references(week,context)
    fixed=tuple(FixedEvidence(input_index=i,reference=references[i],day=s.date,
        reason="COMPETITION" if s.discipline=="competition" else "EXPLICIT_FLEXIBLE_FALSE",known_minutes=s.target_duration_minutes)
        for i,s in enumerate(week.sessions) if i in info.fixed_indices)
    occupied=[]
    for d in info.days:
        rows=[week.sessions[i] for i in d.fixed_indices];training=[s for s in rows if s.discipline!="competition"]
        unknown=sum(s.target_duration_minutes is None for s in training);minutes=sum(s.target_duration_minutes for s in training if s.target_duration_minutes is not None)
        event=any(s.discipline=="competition" for s in rows) or any(g.event_date==d.day for g in context.goals)
        conflict=bool(rows) and ((training and d.available_minutes is None) or (d.available_minutes is not None and minutes>d.available_minutes) or (d.effective_daily_capacity is not None and len(rows)>d.effective_daily_capacity))
        occupied.append(ResidualDay(day=d.day,fixed_count=len(rows),known_fixed_minutes=minutes,unknown_fixed_durations=unknown,
            remaining_minutes=0 if event else None if unknown or d.available_minutes is None else max(0,d.available_minutes-minutes),
            remaining_sessions=0 if event else None if d.effective_daily_capacity is None else max(0,d.effective_daily_capacity-len(rows)),
            state="CONFLICT" if conflict else "EVENT_EXCLUSIVE" if event else "INDETERMINATE" if unknown or d.available_minutes is None else "KNOWN_FOR_INPUT"))
    unknown=[]
    if any(b.coverage in {"PARTIAL","UNKNOWN"} for b in scope):unknown.append("ADJACENT_COVERAGE_INCOMPLETE")
    if any(s.discipline!="competition" and s.target_duration_minutes is None for s in week.sessions):unknown.append("INPUT_DURATION_UNKNOWN")
    if any(s.discipline!="competition" and s.target_duration_minutes is None for b in scope for s in b.sessions):unknown.append("NEIGHBOR_DURATION_UNKNOWN_SOFT_TIME_NOT_INFERRED")
    if any(s.discipline=="competition" and not s.related_goal_ids for s in week.sessions):unknown.append("COMPETITION_MARKER_UNKNOWN")
    before=checked_conflicts(week,context,config,scope)
    fixed_conflicts=checked_conflicts(week,context,config,scope,fixed_only=True)
    fixed_blockers=tuple(x for x in fixed_conflicts if x!="SAME_LONG_SPACING")
    # A fixed/neighbor conflict can be repaired later by its flexible neighbor.
    searches=[];metrics={"seeds":[],"unique":0,"probes":0,"prunes":Counter()};candidate=week
    search_scope=_SearchScope(week,context,config,scope)
    search_scope.candidate_rank = candidate_rank
    if info.outside_week_indices or "WEEKLY_SESSION_LIMIT" in before:
        status="INPUT_CONFLICT"
    elif fixed_blockers:
        status="FIXED_CONFLICT"
    elif "INPUT_DURATION_UNKNOWN" in unknown:
        status="INDETERMINATE"
    elif info.movable_indices:
        candidate=_distribute_week(week,context,config,tuple(s for b in scope for s in b.sessions),
            diagnostics_observer=searches.append,_evolution=metrics,_coordination=search_scope)
        d=searches[0]
        status=("INDETERMINATE" if unknown else "VALID_IN_SCOPED_MODEL") if d.score_terms else ("LIMIT_NO_WITNESS" if d.limit_cutoffs else "NO_WITNESS_IN_CHECKED_MODEL")
    else:
        status="INDETERMINATE" if unknown else "VALID_IN_SCOPED_MODEL"
    after=checked_conflicts(candidate,context,config,scope)
    validate_candidate_identity(week,candidate)
    if after and status=="VALID_IN_SCOPED_MODEL":status="NO_WITNESS_IN_CHECKED_MODEL"
    accepted=status=="VALID_IN_SCOPED_MODEL" and not after
    report=CoordinationResult(input_context=info,boundaries=scope,fixed=fixed,occupancy=tuple(occupied),before_conflicts=before,
        after_conflicts=after,not_evaluable=tuple(unknown),search=searches[0] if searches else None,
        before_scoped_score=tuple(SearchScoreTerm(name=k,value=v) for k,v in zip(score_term_names(context),search_scope.before_score[:-1],strict=True)) if search_scope.before_score is not None else (),
        safe_prunes=tuple(SearchCount(reason=k,count=v) for k,v in sorted(metrics["prunes"].items())),
        session_references=references,input_dates=tuple(s.date for s in week.sessions),
        proposed_dates=tuple(dict(zip(session_references(candidate,context),(s.date for s in candidate.sessions)))[ref] for ref in references),status=status,repair_accepted=accepted)
    return candidate,report


def validate_candidate_identity(original, candidate):
    if original.week_start!=candidate.week_start or original.week_end!=candidate.week_end:
        raise ValueError("COORDINATION_CHANGED_WEEK")
    content=lambda s:s.model_dump_json(exclude={"date","placement"})
    if Counter(map(content,original.sessions))!=Counter(map(content,candidate.sessions)):
        raise ValueError("COORDINATION_CHANGED_SESSION_CONTENT_OR_FREQUENCY")
    fixed=Counter(s.model_dump_json() for s in _fixed(original))
    actual=Counter(s.model_dump_json() for s in candidate.sessions)
    if any(actual[k]<v for k,v in fixed.items()):
        raise ValueError("COORDINATION_MOVED_OR_CHANGED_FIXED_SESSION")


def generated_boundaries(week, weeks, context):
    covered={w.week_start+timedelta(days=i) for w in weeks for i in range((w.week_end-w.week_start).days+1)}
    result=[]
    for start,end in ((week.week_start-timedelta(days=7),week.week_start-timedelta(days=1)),(week.week_end+timedelta(days=1),week.week_end+timedelta(days=7))):
        desired={start+timedelta(days=i) for i in range(7)}
        rows=[(ref,s) for w in weeks for ref,s in zip(session_references(w,context),w.sessions) if start<=s.date<=end]
        coverage=("KNOWN_SESSIONS" if rows else "KNOWN_EMPTY") if desired<=covered else "PARTIAL" if desired&covered else "UNKNOWN"
        result.append(BoundarySnapshot(athlete_id=context.request.athlete_id,context_fingerprint=context.fingerprint,start=start,end=end,
            coverage=coverage,source="GENERATED_FINAL_PLACED_CALENDAR",sessions=tuple(s for _,s in rows),references=tuple(ref for ref,_ in rows)))
    return tuple(result)


def coordinate_horizon(weeks, context, config, *, rank_factory=None):
    """One bounded sweep. Return the retained dates separately from raw proposals."""
    dates=[w.week_start+timedelta(days=i) for w in weeks for i in range((w.week_end-w.week_start).days+1)]
    if len(dates)!=len(set(dates)):
        raise ValueError("OVERLAPPING_GENERATED_WEEK_SCOPES")
    working=list(weeks);reports=[];proposals=[]
    initial=tuple(f"{w.week_start}:{code}" for w in weeks for code in checked_conflicts(w,context,config,generated_boundaries(w,weeks,context)))
    # Exactly one forward sweep, at most one bounded kernel invocation per week.
    for i,w in enumerate(working):
        bounds = generated_boundaries(w,working,context)
        kwargs = {"candidate_rank":rank_factory(i,w,bounds)} if rank_factory else {}
        proposed,report=coordinate_week(w,context,config,boundaries=bounds,**kwargs)
        reports.append(report);proposals.append(proposed)
        if report.repair_accepted:working[i]=proposed
    conflicts=tuple(f"{w.week_start}:{code}" for w in working for code in checked_conflicts(w,context,config,generated_boundaries(w,working,context)))
    accepted=not conflicts and all(r.status=="VALID_IN_SCOPED_MODEL" for r in reports)
    horizon=HorizonCoordinationReport(athlete_id=context.request.athlete_id,context_fingerprint=context.fingerprint,weeks=tuple(reports),
        input_conflicts=initial,final_conflicts=conflicts,candidate_horizon_accepted=accepted,fallback=None if accepted else "RETAIN_INPUT_HORIZON_NO_CERTIFIED_COMPLETE_REPAIR")
    return tuple(working),tuple(proposals),horizon


def observe_generated_horizon(weeks, context, config):
    observer=_observer.get()
    if observer is None:return
    working,proposals,horizon = coordinate_horizon(weeks,context,config)
    observer(horizon)
    from app.domains.planning.calendar_candidate_validation import observe_candidate_horizon
    observe_candidate_horizon(tuple(weeks),tuple(proposals),tuple(working),context,config,horizon)
