"""Bounded deterministic date-only optimization of already prescribed sessions."""
from collections import Counter
from datetime import timedelta
from app.domains.planning.session_compatibility import explicit_doubles, daily_capacity, pair_cost
from app.domains.planning.calendar_search_diagnostics import (
    CalendarSearchDiagnostics, SearchCount, SearchScoreTerm, current_observer,
    current_scope, search_attempt,
)


MAX_SEARCH_NODES = 12000
LONG_TYPES = {"RUN_LONG", "BIKE_LONG"}


def distribute_week(week, context, config, other_sessions=(), status_observer=None, *, diagnostics_observer=None):
    from app.domains.planning.session_planning import SessionPlacementDecision

    movable = tuple(s for s in week.sessions if s.flexible and s.discipline != "competition")
    fixed = tuple(s for s in week.sessions if s not in movable)
    observer = diagnostics_observer if diagnostics_observer is not None else current_observer()
    observed = observer is not None
    scope = current_scope() if observed else {}
    domain_rejections = Counter() if observed else None
    branch_rejections = Counter() if observed else None
    domain_probes = branch_attempts = branch_assignments = complete_assignments = limit_cutoffs = 0

    def emit(*, nodes=0, candidates=(), seed_valid=None, best_score=None, changed=False, searched=False):
        if not observed:
            return
        limitations = ["GLOBAL_FEASIBILITY_NOT_CHECKED", "ONLY_SAME_LONG_BOUNDARY_RULE_IN_SEARCH",
                       "FIXED_DATES_BLOCKED_FIXED_CONTENT_NOT_VALIDATED", "NO_INTRADAY_OR_BRICK_MODEL"]
        if scope.get("boundary_context", "UNDECLARED") == "UNDECLARED":
            limitations.append("ADJACENT_CALENDAR_COVERAGE_UNDECLARED")
        else:
            limitations.append("OUTSIDE_GENERATED_HORIZON_UNKNOWN")
        unknown_duration = any(s.discipline != "competition" and s.target_duration_minutes is None for s in week.sessions)
        input_quality = "KNOWN_FOR_CHECKED_SCOPE"
        if unknown_duration:
            input_quality = "INSUFFICIENT"
            limitations.append("DURATION_UNKNOWN_LEGACY_ZERO_ARITHMETIC_NOT_CERTIFIED")
        if week.week_end < week.week_start:
            input_quality = "INVALID"
            limitations.append("INVALID_WEEK_RANGE_NOT_CERTIFIED")
        names = (("preferred_free_day_session_uses", "long_day_misses", "strength_adjacencies",
                  "pre_event_rest_uses", "key_spacing_conflicts", "same_type_adjacencies", "long_adjacencies")
                 if context.preferences.target_sessions_per_week is not None else
                 ("strength_adjacencies", "rest_uses", "long_day_misses", "key_spacing_conflicts",
                  "same_type_adjacencies", "long_adjacencies"))
        names += (("pairing_cost",) if explicit_doubles(context) else ())
        names += ("same_type_spacing", "sport_adjacencies", "similar_adjacencies")
        names += (("double_pairs",) if explicit_doubles(context) else ())
        names += ("concentration",)
        witness = best_score is not None
        observer(CalendarSearchDiagnostics(
            week_start=week.week_start, attempt=scope.get("attempt", "direct"),
            intended_training_sessions=scope.get("intended"), input_unplaced_sessions=scope.get("unplaced"),
            input_training_sessions=sum(s.discipline != "competition" for s in week.sessions),
            movable_sessions=len(movable), fixed_sessions=len(fixed),
            boundary_context=scope.get("boundary_context", "UNDECLARED"),
            supplied_neighbor_sessions=len(other_sessions) if hasattr(other_sessions, "__len__") else None,
            pair_policy_applied=explicit_doubles(context), domain_probes=domain_probes,
            domain_sizes=tuple(len(c) for c in candidates),
            domain_rejections=tuple(SearchCount(reason=k, count=v) for k,v in sorted(domain_rejections.items())),
            states_visited=nodes, branch_attempts=branch_attempts,
            branch_rejections=tuple(SearchCount(reason=k, count=v) for k,v in sorted(branch_rejections.items())),
            branch_assignments=branch_assignments, complete_assignments_evaluated=complete_assignments,
            node_limit=MAX_SEARCH_NODES, node_threshold_reached=nodes >= MAX_SEARCH_NODES,
            limit_cutoffs=limit_cutoffs, initial_seed_valid_in_model=seed_valid,
            input_quality=input_quality,
            outcome=("WITNESS_IN_CHECKED_MODEL" if witness else "NO_WITNESS_IN_CHECKED_MODEL") if searched else "NOT_EVALUATED",
            termination=("NODE_LIMIT" if limit_cutoffs else "EXHAUSTED_CHECKED_MODEL") if searched else "NO_MOVABLE_SESSIONS",
            optimality=("WITHIN_CHECKED_MODEL" if witness and not limit_cutoffs and input_quality == "KNOWN_FOR_CHECKED_SCOPE" else "NOT_PROVEN") if searched else "NOT_EVALUATED",
            assigned_movable_in_witness=len(movable) if witness else None,
            score_terms=tuple(SearchScoreTerm(name=k, value=v) for k,v in zip(names, best_score[:-1], strict=True)) if witness else (),
            tie_break_dates=tuple(best_score[-1]) if witness else (), returned_calendar_changed=changed,
            limitations=tuple(limitations), notes=tuple(scope.get("notes", ())),
        ))

    if not movable:
        if status_observer is not None:
            status_observer(True)
        emit()
        return week
    slots = {s.weekday: s for s in context.preferences.availability_slots}
    days = tuple(week.week_start + timedelta(days=i) for i in range((week.week_end - week.week_start).days + 1))
    events = {g.event_date for g in context.goals}
    primary_rest = {g.event_date - timedelta(days=1) for g in context.goals if g.priority == "A"}
    compatible_doubles = explicit_doubles(context)
    explicit_preferences = context.preferences.target_sessions_per_week is not None
    pairing = tuple(tuple(pair_cost(a,b,context) for b in movable) for a in movable) if compatible_doubles else ()
    fixed_dates = {s.date for s in fixed} | events

    def preferred(s):
        return (context.preferences.preferred_long_run_day if s.session_type.value == "RUN_LONG"
                else context.preferences.preferred_long_bike_day if s.session_type.value == "BIKE_LONG" else None)

    def valid(s, day):
        nonlocal domain_probes
        if observed:
            domain_probes += 1
        slot = slots.get(day.weekday())
        if day in fixed_dates or slot is None or slot.max_sessions <= 0:
            if observed:
                domain_rejections["EVENT_DATE" if day in events else "FIXED_SESSION_DATE" if day in fixed_dates else "SLOT_UNAVAILABLE"] += 1
            return False
        if (s.target_duration_minutes or 0) > slot.available_minutes:
            if observed:
                domain_rejections["INDIVIDUAL_DURATION_EXCEEDS_SLOT"] += 1
            return False
        if s.discipline == "strength" and any(0 < (e - day).days <= 2 for e in events):
            if observed:
                domain_rejections["EXISTING_PRE_EVENT_STRENGTH_RULE"] += 1
            return False
        if s.session_type.value in LONG_TYPES and any(
            t.session_type == s.session_type and abs((day - t.date).days) < config.minimum_same_long_spacing_days
            for t in other_sessions
        ):
            if observed:
                domain_rejections["EXISTING_NEIGHBOR_LONG_SPACING"] += 1
            return False
        return True

    candidates = tuple(tuple(d for d in days if valid(s, d)) for s in movable)

    def score(dates):
        strength_adj = type_adj = long_adj = sport_adj = similar_adj = spacing = concentration = 0
        pairing_cost = double_count = 0
        for i, (s, d) in enumerate(zip(movable, dates)):
            for j, (t, e) in enumerate(zip(movable[:i], dates[:i])):
                gap = abs((d - e).days)
                if compatible_doubles and gap == 0:
                    cost = pairing[i][j]
                    pairing_cost += cost if cost is not None else 100
                    double_count += 1
                adjacent = gap <= 1
                same_type = s.session_type == t.session_type
                strength_adj += adjacent and s.discipline == t.discipline == "strength"
                type_adj += adjacent and same_type
                long_adj += adjacent and s.session_type.value in LONG_TYPES and t.session_type.value in LONG_TYPES
                sport_adj += adjacent and s.discipline == t.discipline
                similar_adj += adjacent and s.purpose == t.purpose and s.intensity == t.intensity
                spacing += (len(days) - gap) ** 2 if same_type else 0
                concentration += (len(days) - gap) ** 2
        rest = sum(d in primary_rest or d.weekday() in context.preferences.preferred_rest_days for d in dates)
        explicit_rest = sum(d.weekday() in context.preferences.preferred_rest_days for d in dates)
        domain_rest = sum(d in primary_rest for d in dates)
        long_pref = sum(preferred(s) is not None and preferred(s) != d.weekday() for s, d in zip(movable, dates))
        key_conflicts = sum(
            abs((d - e).days) < config.minimum_gap_between_key_sessions_days
            for i, (s, d) in enumerate(zip(movable, dates)) if s.key_session
            for t, e in zip(movable[:i], dates[:i]) if t.key_session
        )
        prefix = ((explicit_rest, long_pref, strength_adj, domain_rest, key_conflicts, type_adj, long_adj)
                  if explicit_preferences else (strength_adj, rest, long_pref, key_conflicts, type_adj, long_adj))
        # A compatible double can win on rest/long/key spacing. When those
        # outcomes tie, prefer fewer doubles rather than filling daily capacity.
        return (prefix + ((pairing_cost,) if compatible_doubles else ())
                + (spacing, sport_adj, similar_adj)
                + ((double_count,) if compatible_doubles else ()) + (concentration, tuple(dates)))

    original = tuple(s.date for s in movable)
    best = original
    def feasible(dates):
        for day in set(dates):
            group = [s for s, d in zip(movable, dates) if d == day]
            slot = slots.get(day.weekday())
            if slot is None or len(group) > daily_capacity(context, slot, config) or sum(s.target_duration_minutes or 0 for s in group) > slot.available_minutes:
                return False
            if compatible_doubles and any(pair_cost(a,b,context) is None for i,a in enumerate(group) for b in group[:i]):
                return False
        return all(d in options for d, options in zip(dates, candidates))
    seed_valid = feasible(original)
    best_score = score(best) if seed_valid else None
    nodes = 0
    counts = Counter()
    minutes = Counter()
    order = sorted(range(len(movable)), key=lambda i: (len(candidates[i]), i))
    if explicit_preferences:
        order = sorted(order, key=lambda i: (len(candidates[i]), preferred(movable[i]) is None, not movable[i].key_session, i))
        candidates = tuple(tuple(sorted(options, key=lambda day: (
            preferred(s) is not None and preferred(s) != day.weekday(),
            day in primary_rest or day.weekday() in context.preferences.preferred_rest_days,
            day != s.date, day))) for s, options in zip(movable, candidates))
    assigned = list(original)
    occupants = {day: [] for day in days}
    capacities = {day: daily_capacity(context,slots[day.weekday()],config) for day in days if day.weekday() in slots}

    def search(depth):
        nonlocal nodes, best, best_score
        nonlocal branch_attempts, branch_assignments, complete_assignments, limit_cutoffs
        if nodes >= MAX_SEARCH_NODES:
            if observed:
                limit_cutoffs += 1
            return
        nodes += 1
        if depth == len(order):
            if observed:
                complete_assignments += 1
            value = score(assigned)
            if best_score is None or value < best_score:
                best, best_score = tuple(assigned), value
            return
        i = order[depth]
        s = movable[i]
        for day in candidates[i]:
            if observed:
                branch_attempts += 1
            slot = slots[day.weekday()]
            capacity = capacities[day]
            duration = s.target_duration_minutes or 0
            if counts[day] >= capacity or minutes[day] + duration > slot.available_minutes:
                if observed:
                    branch_rejections["DAILY_SESSION_LIMIT" if counts[day] >= capacity else "DAILY_MINUTES"] += 1
                continue
            if compatible_doubles and any(pairing[i][j] is None for j in occupants[day]):
                if observed:
                    branch_rejections["PAIR_INCOMPATIBLE"] += 1
                continue
            if observed:
                branch_assignments += 1
            assigned[i] = day
            counts[day] += 1
            minutes[day] += duration
            occupants[day].append(i)
            search(depth + 1)
            occupants[day].pop()
            counts[day] -= 1
            minutes[day] -= duration

    search(0)
    if status_observer is not None:
        status_observer(best_score is not None)
    emit(nodes=nodes, candidates=candidates, seed_valid=seed_valid, best_score=best_score,
         changed=best != original, searched=True)
    if best == original:
        return week
    updated = tuple(s.model_copy(update={
        "date": day,
        "placement": SessionPlacementDecision(
            code="WEEKLY_STRUCTURAL_DISTRIBUTION", preferred_date_used=preferred(s) == day.weekday(),
            context={"search_nodes": nodes, "search_limit_reached": nodes >= MAX_SEARCH_NODES,
                     "strength_adjacencies": best_score[2] if explicit_preferences else best_score[0],
                     "same_type_adjacencies": best_score[5] if explicit_preferences else best_score[4],
                     "reason": "improves_weekly_spacing", "original_date": (
                         s.placement.context.get("original_date", s.date.isoformat())
                         if s.placement.code == "WEEKLY_STRUCTURAL_DISTRIBUTION" and s.placement.context.get("distributed_date") == s.date.isoformat()
                         else s.date.isoformat()),
                     "distributed_date": day.isoformat()},
        ),
    }) for s, day in zip(movable, best))
    sessions = tuple(sorted((*fixed, *updated), key=lambda s: (s.date, s.session_type.value, s.discipline)))
    occupied = {s.date for s in sessions}
    warnings = week.warnings
    if compatible_doubles:
        from app.domains.planning.contracts import PlanningWarning
        # Replace only date-derived warnings on an actually changed calendar.
        # Keeping greedy warnings here would claim a now-free Monday is used.
        derived = {'PREFERRED_REST_DAY_UNAVAILABLE','PREFERRED_LONG_DAY_UNAVAILABLE','KEY_SESSION_SPACING_CONSTRAINT'}
        warnings = [w for w in warnings if w.code not in derived]
        used_rest = sorted({s.date.weekday() for s in sessions if s.date.weekday() in context.preferences.preferred_rest_days})
        if used_rest:
            warnings.append(PlanningWarning(code='PREFERRED_REST_DAY_UNAVAILABLE',context={'weekdays':','.join(map(str,used_rest))}))
        if len(days) == 7:
            warnings.extend(PlanningWarning(code='PREFERRED_LONG_DAY_UNAVAILABLE',context={'discipline':s.discipline,'preferred_weekday':preferred(s)})
                for s in sessions if preferred(s) is not None and preferred(s) != s.date.weekday())
        keys = [s for s in sessions if s.key_session]
        warnings.extend(PlanningWarning(code='KEY_SESSION_SPACING_CONSTRAINT',context={'date':s.date.isoformat()})
            for i,s in enumerate(keys) if any(abs((s.date-t.date).days)<config.minimum_gap_between_key_sessions_days for t in keys[:i]))
        warnings = tuple(sorted(warnings,key=lambda w:(w.code,str(w.context))))
    return week.model_copy(update={"sessions": sessions, "rest_dates": tuple(d for d in days if d not in occupied),"warnings":warnings})


def refresh_explicit_date_warnings(week, context, config):
    """Evaluate final dates even if the optimizer kept its input unchanged."""
    from app.domains.planning.contracts import PlanningWarning
    derived = {"PREFERRED_REST_DAY_UNAVAILABLE", "PREFERRED_LONG_DAY_UNAVAILABLE", "KEY_SESSION_SPACING_CONSTRAINT"}
    warnings = [w for w in week.warnings if w.code not in derived]
    training = [s for s in week.sessions if s.discipline != "competition"]
    used_rest = sorted({s.date.weekday() for s in training if s.date.weekday() in context.preferences.preferred_rest_days})
    if used_rest:
        warnings.append(PlanningWarning(code="PREFERRED_REST_DAY_UNAVAILABLE", context={"weekdays": ",".join(map(str, used_rest))}))
    if (week.week_end - week.week_start).days == 6:
        for s in training:
            day = context.preferences.preferred_long_run_day if s.session_type.value == "RUN_LONG" else context.preferences.preferred_long_bike_day if s.session_type.value == "BIKE_LONG" else None
            if day is not None and s.date.weekday() != day:
                warnings.append(PlanningWarning(code="PREFERRED_LONG_DAY_UNAVAILABLE", context={"discipline": s.discipline, "preferred_weekday": day}))
    keys = [s for s in week.sessions if s.key_session]
    warnings.extend(PlanningWarning(code="KEY_SESSION_SPACING_CONSTRAINT", context={"date": s.date.isoformat()})
                    for i, s in enumerate(keys) if any(abs((s.date - t.date).days) < config.minimum_gap_between_key_sessions_days for t in keys[:i]))
    return week.model_copy(update={"warnings": tuple(sorted(warnings, key=lambda w: (w.code, str(w.context))))})


def distribute_structural_week(week, context, config, other_sessions, budget, needs, outcome):
    """Try the complete fixed intent list before retaining a constrained subset.

    The existing bounded optimizer owns dates only. Every omitted intent remains
    in the external execution result, including a search-limit/feasibility reason.
    """
    from app.domains.planning.session_planning import _prescribe_need, SessionPlacementDecision
    event_count = sum(s.discipline == "competition" for s in week.sessions)
    complete_fits_weekly_limit = (len(needs) <= budget.max_sessions and
                                 len(needs) + event_count <= context.preferences.max_sessions_per_week)
    if outcome and complete_fits_weekly_limit:
        pending = tuple(_prescribe_need(needs[i], budget, config, week.week_start,
                        SessionPlacementDecision(code="UNPLACED_INTENT_SEED")) for i in sorted(outcome))
        candidate = week.model_copy(update={"sessions": (*week.sessions, *pending)})
        status = []
        with search_attempt("complete_intent", len(needs), len(outcome)):
            result = distribute_week(candidate, context, config, other_sessions, status.append)
        if status and status[0]:
            if len(result.sessions) != len(candidate.sessions):
                raise ValueError("DISTRIBUTION_CHANGED_SESSION_COUNT")
            outcome.clear()
            return result
    notes = ("FULL_ATTEMPT_NOT_RUN_WEEKLY_LIMIT",) if outcome and not complete_fits_weekly_limit else ()
    with search_attempt("retained_week", len(needs), len(outcome), notes):
        result = distribute_week(week, context, config, other_sessions)
    if len(result.sessions) != len(week.sessions):
        raise ValueError("DISTRIBUTION_CHANGED_SESSION_COUNT")
    return result
