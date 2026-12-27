"""V5 date-only counterfactual. No authority to publish or alter prescriptions."""
from collections import Counter
from datetime import date
from decimal import Decimal
from functools import lru_cache
from itertools import permutations
from typing import Literal
from uuid import UUID

from .calendar_candidate_validation import validate_calendar_candidate
from .calendar_coordination import coordinate_horizon, generated_boundaries, session_references
from .calendar_search_context import score_term_names
from .contracts import FrozenModel, context_fingerprint
from .recovery import permits, protect
from .session_compatibility import daily_capacity, explicit_doubles, pair_cost
from pydantic import model_validator
from .weekly_distribution import LONG_TYPES

SPORTS = {"swim": "swimming", "bike": "cycling", "run": "running"}
PATTERNS = {"triathlon": (("cycling", "running"),),
            "duathlon": (("running", "cycling", "running"), ("running", "cycling"), ("cycling", "running")),
            "aquathlon": (("swimming", "running"),)}


class Component(FrozenModel):
    reference: str
    order: int
    sport: str
    role: str
    minutes: int
    allocated: Decimal | None


class Brick(FrozenModel):
    version: Literal["BRICK_V1"] = "BRICK_V1"
    identity: str
    goal: UUID
    day: date
    objective: str
    components: tuple[Component, ...]
    sessions: int
    minutes: int
    allocated: Decimal | None


    @model_validator(mode="after")
    def consistent(self):
        parts = self.components
        if (tuple(p.sport for p in parts) not in sum(PATTERNS.values(), ())
                or tuple(p.order for p in parts) != tuple(range(1, len(parts)+1))
                or len({p.reference for p in parts}) != len(parts)
                or self.sessions != len(parts) or self.minutes != sum(p.minutes for p in parts)
                or self.allocated != (sum(p.allocated for p in parts) if all(p.allocated is not None for p in parts) else None)):
            raise ValueError("BRICK_COMPONENT_ACCOUNTING")
        return self


def options(week, context, phase, config):
    """Preselect sport-specific combinations independently of date coincidence."""
    if phase not in {"BUILD", "SPECIFIC"} or any(s.discipline == "competition" for s in week.sessions):
        return []
    recent = {s.sport: s for w in context.training.windows if w.days == 28 for s in w.sports}
    result = []
    for goal in sorted(context.goals, key=lambda g: (g.event_date, g.priority)):
        if goal.priority == "C" or goal.event_date <= week.week_end:
            continue
        legs = sorted(goal.segments, key=lambda leg: leg.position)
        route = tuple(SPORTS[leg.sport] for leg in legs)
        for pattern in PATTERNS.get(goal.category.lower(), ()):
            if not any(route[i:i+len(pattern)] == pattern for i in range(len(route))):
                continue
            # A missing history or a leg beyond observed distance precludes a rehearsal.
            if any(sport not in recent or recent[sport].activity_count < pattern.count(sport)
                   or (recent[sport].longest_distance_m or 0) < sum(
                       leg.distance_m for leg in legs if SPORTS[leg.sport] == sport)
                   for sport in pattern):
                continue
            pool = [i for i,s in enumerate(week.sessions) if s.flexible and s.target_duration_minutes
                    and s.discipline in pattern and s.intensity.value in {"EASY", "MODERATE"}
                    and s.session_type.value not in LONG_TYPES and goal.competition_goal_id in s.related_goal_ids]
            for indices in permutations(pool, len(pattern)):
                group = [week.sessions[i] for i in indices]
                if tuple(s.discipline for s in group) != pattern or sum(s.key_session for s in group) > 1:
                    continue
                if any(pair_cost(s,t,context) is None for s,t in zip(group,group[1:])):
                    continue
                if explicit_doubles(context) and any(pair_cost(s,t,context) is None for i,s in enumerate(group) for t in group[:i]):
                    continue
                result.append((goal, indices))
    return result


def prescribe(week, context, config, phase):
    refs = session_references(week, context)
    for goal, indices in options(week, context, phase, config):
        day = week.sessions[indices[0]].date
        if set(indices) != {i for i,s in enumerate(week.sessions) if s.date == day}:
            continue
        if any(p.day == day for p in config.protection):
            continue
        group = [week.sessions[i] for i in indices]
        slot = next((x for x in context.preferences.availability_slots if x.weekday == day.weekday()), None)
        minutes = sum(s.target_duration_minutes for s in group)
        if not slot or minutes > slot.available_minutes or len(group) > daily_capacity(context,slot,config):
            continue
        parts = tuple(Component(reference=refs[i], order=n, sport=s.discipline, role=s.session_type.value,
                                minutes=s.target_duration_minutes, allocated=s.target_load)
                      for n,(i,s) in enumerate(zip(indices, group), 1))
        identity = context_fingerprint(dict(goal=str(goal.competition_goal_id), day=str(day),
                                            components=[p.reference for p in parts]))
        objective = {"duathlon":"Ensayar el cambio de ritmo entre carrera y bicicleta",
                     "triathlon":"Adaptar la zancada al bajar de la bicicleta",
                     "aquathlon":"Retomar la carrera tras la natación"}[goal.category.lower()]
        return Brick(identity=identity, goal=goal.competition_goal_id, day=day, objective=objective,
                     components=parts, sessions=len(parts), minutes=minutes,
                     allocated=sum(p.allocated for p in parts) if all(p.allocated is not None for p in parts) else None)
    return None


def pressure(rows, gap):
    keys = [s for s in rows if s.key_session or s.intensity.value in {"HARD","EVENT"}]
    return sum(abs((s.date-t.date).days) < gap for i,s in enumerate(keys) for t in keys[:i])


def ranking(week, context, config, phase, boundaries):
    names = score_term_names(context)
    movable = [s for s in week.sessions if s.flexible and s.discipline != "competition"]
    fixed = [s for s in week.sessions if s not in movable]
    anchors = fixed + [s for b in boundaries for s in b.sessions]
    demanding = [i for i,s in enumerate(movable) if s.key_session or s.intensity.value == "HARD"]
    near = [s.date for s in anchors if s.key_session or s.intensity.value in {"HARD","EVENT"}]
    indices = [i for i,s in enumerate(week.sessions) if s.flexible and s.discipline != "competition"]
    combos = [tuple(indices.index(i) for i in group) for _,group in options(week,context,phase,config)]
    gap = config.minimum_gap_between_key_sessions_days
    def totals(dates):
        minutes = Counter()
        for s,d in zip(movable, dates):
            minutes[d] += s.target_duration_minutes or 0
        for s in fixed:
            minutes[s.date] += s.target_duration_minutes or 0
        return max(minutes.values(), default=0), len(week.sessions)-len(minutes)
    peak, doubles = totals([s.date for s in movable])

    @lru_cache(maxsize=2)
    def rank(score):
        dates = score[-1]
        m = dict(zip(names, score))
        high, count = totals(dates)
        intense = [dates[i] for i in demanding]
        adjacent = sum(abs((d-e).days)<gap for i,d in enumerate(intense) for e in near+intense[:i])
        rehearsal = any(all(dates[i] == dates[group[0]] for i in group) for group in combos)
        return (m.get("preferred_free_day_session_uses", m.get("rest_uses")), m.get("pre_event_rest_uses",0),
                high > peak, count > doubles, m["strength_adjacencies"], adjacent, m["key_spacing_conflicts"],
                m["long_adjacencies"], m["long_day_misses"], m["same_type_adjacencies"],
                count, not rehearsal, score)
    return rank


def review(artifact, context, config, *, evaluate=None):
    if config.policy != "HYBRID_VOLUME_V5" or artifact.context_fingerprint != context.fingerprint:
        raise ValueError("DISTRIBUTION_SCOPE_MISMATCH")
    config = protect(context, artifact.season_structure, config)
    weeks = artifact.session_plan.weeks
    phases = [w.intent.phase for w in artifact.structural_planning.weeks]
    working, _, horizon = coordinate_horizon(weeks, context, config,
        rank_factory=lambda i,w,b: ranking(w,context,config,phases[i],b))
    traces = horizon.weeks

    result = {}
    events = {g.event_date for g in context.goals}
    for old,new,phase,trace in zip(weeks, working, phases, traces, strict=True):
        bounds = generated_boundaries(new,working,context)
        check = validate_calendar_candidate(old,new,context,config,boundaries=bounds,search=trace.search)
        evaluation = evaluate(new,check) if evaluate else None
        reasons = list(check.reasons) + list(trace.not_evaluable)
        if not trace.repair_accepted:
            reasons.append("REPAIR_NOT_RETAINED")
        if evaluation is None:
            reasons.append("NO_UNIFIED_EVALUATION")
        if any(not permits(config,s.date,s.session_type,s.target_duration_minutes,key=s.key_session,events=events)
               for s in new.sessions if s.discipline != "competition"):
            reasons.append("RECOVERY")
        def scoped(w, horizon):
            gap = config.minimum_gap_between_key_sessions_days
            return [pressure(w.sessions+b.sessions,gap) - pressure(w.sessions,gap) - pressure(b.sessions,gap)
                    for b in generated_boundaries(w,horizon,context)]
        cross_before, cross_after = scoped(old,weeks), scoped(new,working)
        if any(a>b for a,b in zip(cross_after,cross_before)):
            reasons.append("INTENSITY_INCREASE")
        blocked = check.hard_conflicts or check.integrity_issues or "RECOVERY" in reasons
        brick = None if blocked else prescribe(new,context,config,phase)
        before = dict(zip(session_references(old,context),old.sessions))
        items = []
        for ref,s in zip(session_references(new,context),new.sessions):
            group = [t for t in new.sessions if t.date==s.date]
            kind = ("competition" if s.discipline=="competition" else "single" if len(group)==1 else
                    "brick" if brick and brick.day==s.date else
                    "complementary" if any(t.discipline=="strength" for t in group) else "independent")
            pref = {"RUN_LONG":context.preferences.preferred_long_run_day,
                    "BIKE_LONG":context.preferences.preferred_long_bike_day}.get(s.session_type.value)
            items.append(dict(reference=ref, role=s.session_type.value, original=str(before[ref].date), day=str(s.date),
                              kind=kind, minutes=s.target_duration_minutes, key=s.key_session,
                              missed_long=pref is not None and s.date.weekday()!=pref,
                              missed_rest=s.date.weekday() in context.preferences.preferred_rest_days))
        result[str(old.week_start)] = dict(version="DISTRIBUTION_V1", activation_authorized=False,
            fallback="V5", reasons=sorted(set(reasons)), coverage=[b.coverage for b in bounds],
            before=pressure(old.sessions,config.minimum_gap_between_key_sessions_days),
            after=pressure(new.sessions,config.minimum_gap_between_key_sessions_days),
            cross_before=cross_before, cross_after=cross_after,
            evaluation=evaluation, hard=list(check.hard_conflicts), integrity=list(check.integrity_issues),
            comparison=check.comparison, items=items, brick=brick.model_dump(mode="json") if brick else None)
    return result
