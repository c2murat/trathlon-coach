"""V5. Calendar protection independent of the dominant weekly template."""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from .contracts import FrozenModel
from .multi_volume import ProgressiveVolumeConfig, _evidence
from .season_structure import SeasonStructureConfig


class Protection(FrozenModel):
    day: date
    event: date
    priority: str
    demand: str
    source: str
    active: bool


class RecoveryConfig(ProgressiveVolumeConfig):
    policy: str = "HYBRID_VOLUME_V5"
    protection: tuple[Protection, ...] = ()


def window(context, goal, days, config, observations=()):
    """Only observed, complete day loads can escalate demand. Never infer race splits."""
    distances = Counter()
    for leg in goal.segments:
        distances[{"run":"running", "bike":"cycling", "swim":"swimming"}[leg.sport]] += leg.distance_m
    recent = next((w for w in context.training.windows if w.days == 28), None)
    longest = {s.sport:s.longest_distance_m for s in recent.sports} if recent else {}
    demand = "within_history"
    if not distances or any(not longest.get(s) for s in distances):
        demand = "unknown"
    if any(longest.get(s) and meters > longest[s] for s, meters in distances.items()):
        demand = "above_history"
    event = goal.event_date
    source = "projected"
    if event < context.request.planning_date:
        observed = [r for r in observations if r.local_date == event and not r.commute]
        source = "unconfirmed" if goal.status != "completed" else "completed_unknown_load"
        if goal.status == "completed" and observed and all(r.load is not None for r in observed):
            source = "observed_day"
            if recent and recent.total_training_load and recent.training_days:
                if sum(r.load for r in observed) > recent.total_training_load / recent.training_days:
                    demand = "above_history"
            else:
                demand = "unknown"
    # Reuse the intermediate strategic window as a floor for uncertain or
    # exceptional exposure, independently of the sporting priority.
    defaults = SeasonStructureConfig(version="V5", algorithm_version="V5")
    if demand != "within_history":
        days = max(days, defaults.recovery_days_b)
    status = context.training_status
    if source == "observed_day" and status and not status.is_warmup and status.local_date >= event and status.form < 0:
        days = max(days, defaults.recovery_days_a)
        demand = "negative_form"
    cycling = next((h for h in config.horizons if h.sport == "cycling"), None)
    support = _evidence(cycling, 1) if cycling else {}
    eligible = (demand == "within_history" and source in {"projected", "observed_day"}
                and support.get("recent") and support["active"] >= 3
                and support["long"] >= config.minimum_session_minutes)
    for offset in range(1, days + 1):
        day = event + timedelta(days=offset)
        if day < context.request.start_date or any(g.event_date == day for g in context.goals):
            continue
        active = bool(eligible and offset == days and offset > 1
                      and day.weekday() not in context.preferences.preferred_rest_days
                      and not any(g.event_date == day + timedelta(days=1) for g in context.goals)
                      and any(s.weekday == day.weekday() and s.max_sessions and
                              s.available_minutes >= config.minimum_session_minutes
                              for s in context.preferences.availability_slots))
        yield Protection(day=day, event=event, priority=goal.priority, demand=demand, source=source, active=active)


def protect(context, season, config):
    days = list(config.protection)
    for marker in season.competition_markers:
        goal = next(g for g in context.goals if g.competition_goal_id == marker.goal_id)
        days.extend(window(context, goal, marker.recovery_days, config))
    return config.model_copy(update={"protection": tuple(days)})


def permits(config, day, role, minutes, *, key=False, events=()):
    if key and any(0 < (event - day).days < config.minimum_gap_between_key_sessions_days for event in events):
        return False
    limits = [p for p in config.protection if p.day == day]
    if not limits and role.name == "BIKE_RECOVERY":
        # A converted support must stay in the recovery window.
        return not any(p.active and p.day.isocalendar()[:2] == day.isocalendar()[:2] for p in config.protection)
    return not limits or (len(limits) == 1 and limits[0].active
                          and role.name == "BIKE_RECOVERY" and minutes == config.minimum_session_minutes)


def stabilize(previous, counts, budget, config, trace):
    """Retain the incumbent when a single share unit can reverse the last seat."""
    from .session_planning import _shadow_reason
    if (budget.available_days_in_horizon != 7 or budget.competition_goal_ids
            or budget.dominant_phase.value not in {"BASE", "BUILD", "SPECIFIC", "MAINTENANCE"}):
        return counts
    added = Counter(counts) - Counter(previous)
    removed = Counter(previous) - Counter(counts)
    if (set(previous) == set(counts) and sum(added.values()) == sum(removed.values()) == 1
            and counts["strength"] == previous["strength"]):
        winner, loser = next(iter(added)), next(iter(removed))
        shares = {d.discipline:d.target_share for d in budget.disciplines}
        unit = Decimal("0.01")
        reversible = ((shares[winner] - unit) / counts[winner]
                      <= (shares[loser] + unit) / previous[loser])
        horizon = next((h for h in config.horizons if h.sport == winner), None)
        supported = horizon and _evidence(horizon, counts[winner])["supported"] is not None
        incumbent = next((h for h in config.horizons if h.sport == loser), None)
        replicated = incumbent and _evidence(incumbent, previous[loser])["supported"] is not None
        keep = reversible and (not supported or bool(replicated))
        _shadow_reason(trace, "V5_KEEP_MIX" if keep else "V5_CHANGE_MIX", "recovery.stabilize",
                       winner=winner, loser=loser, reversible=reversible, supported=bool(supported), incumbent_supported=bool(replicated))
        if keep:
            return dict(previous)
    previous.clear()
    previous.update(counts)
    return counts
