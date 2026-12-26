"""Opt-in endurance bounds, between weekly composition and volume projection."""
from datetime import date
from statistics import median_low
from uuid import UUID

from .contracts import FrozenModel
from .session_planning import SessionPlanningConfig
from .weekly_intent import reason


class RecentVolume(FrozenModel):
    sport: str
    active_weeks: int
    recent: bool
    weekly: int
    frequency: int
    long: int
    ordinary: int | None


class HybridVolumeConfig(SessionPlanningConfig):
    athlete_id: UUID
    as_of: date
    profiles: tuple[RecentVolume, ...]


def summarize_history(rows, as_of):
    """Four disjoint trailing weeks. Never infer an easy intensity from a duration."""
    profiles = []
    for sport in ("running", "cycling", "swimming"):
        weeks = [[] for _ in range(4)]
        for row in rows:
            age = (as_of - row.local_date).days
            if (row.sport == sport and 1 <= age <= 28 and not row.commute
                    and row.duration and row.duration >= 60 and row.distance and row.distance > 0):
                weeks[(age - 1) // 7].append(int(row.duration // 60))
        # One vote per week, so neither a dense week nor a single race sets capacity.
        ordinary = [median_low(sorted(w)[:-1]) for w in weeks if len(w) > 1]
        profiles.append(RecentVolume(
            sport=sport, active_weeks=sum(bool(w) for w in weeks), recent=bool(weeks[0]),
            weekly=median_low(map(sum, weeks)), frequency=median_low(map(len, weeks)),
            long=median_low(max(w, default=0) for w in weeks),
            ordinary=median_low(ordinary) if len(ordinary) >= 3 else None))
    return tuple(profiles)


def individualize(context, budget, intent, config, previous_long):
    if config.athlete_id != intent.athlete_id or config.as_of != context.request.planning_date:
        raise ValueError("HYBRID_HISTORY_SCOPE_MISMATCH")
    adjustments = {a.code for a in budget.adjustments}
    protected = (budget.available_days_in_horizon != 7 or budget.competition_reserved_capacity
                 or budget.competition_goal_ids or any(p.phase.value not in {"BASE", "BUILD", "SPECIFIC"}
                                                       for p in budget.phase_exposure)
                 or adjustments & {"DELOAD", "TAPER", "RECOVERY", "COMPETITION", "STATUS_MODERATION"})
    # A reduced budget or a binding availability cap precludes growth. No conversion
    # of heterogeneous load points into minutes, even with complete coverage.
    grow = (budget.target_load is not None and budget.baseline_load is not None
            and budget.target_load >= budget.baseline_load > 0 and "AVAILABILITY_CAP" not in adjustments)
    slots = {s.weekday: s.available_minutes for s in context.preferences.availability_slots if s.max_sessions}
    longest_slot = max(slots.values(), default=0)
    sessions = list(intent.session_intents)
    room = budget.total_available_minutes - sum(s.target_duration_minutes for s in sessions)
    for profile in config.profiles:
        sport = profile.sport
        indices = [i for i, s in enumerate(sessions) if s.sport == sport]
        if not indices:
            continue
        reliable = profile.recent and profile.active_weeks >= 3
        fixed = [i for i in indices if sessions[i].role not in {
            "RUN_LONG", "BIKE_LONG", "RUN_EASY", "BIKE_EASY", "BIKE_ENDURANCE",
            "SWIM_EASY", "SWIM_AEROBIC", "SWIM_ENDURANCE"}]
        adjustable = [i for i in indices if i not in fixed]
        remaining = profile.weekly - sum(sessions[i].target_duration_minutes for i in fixed)
        floor = config.minimum_session_minutes
        # A weekly median is a ceiling for *new growth*, not a time bank that
        # must be exhausted. Never squeeze a role into the leftover minutes.
        ordered = sorted(adjustable, key=lambda i: not sessions[i].role.endswith("_LONG"))
        unsupported = len(indices) > profile.frequency
        conflict = unsupported or remaining < floor * len(ordered)
        reserve = sum(min(sessions[i].target_duration_minutes, profile.ordinary or sessions[i].target_duration_minutes)
                      for i in ordered if not sessions[i].role.endswith("_LONG"))
        long_target = None
        for pos, i in enumerate(ordered + fixed):
            s = sessions[i]
            t = s.progression
            old = target = s.target_duration_minutes
            cap = t.cap_minutes
            why = "ROLE"
            if not reliable:
                why = "SPARSE"
            elif protected:
                why = "PROTECTED"
                if ("DELOAD" in adjustments and i in adjustable and not s.role.endswith("_LONG")
                        and profile.ordinary is not None and floor <= profile.ordinary < old):
                    target = profile.ordinary
                    why = "DELOAD"
            elif i in adjustable:
                left = len(ordered) - pos
                available = slots.get(s.preferred_day, longest_slot) if s.preferred_day is not None else longest_slot
                limit = min(available, old + max(0, room))
                if not grow or unsupported:
                    limit = min(limit, old)
                if s.role.endswith("_LONG"):
                    safety = config.long_run_safety_cap_minutes if sport == "running" else config.long_bike_safety_cap_minutes
                    step = config.long_run_progression_minutes if sport == "running" else config.long_bike_progression_minutes
                    prior = previous_long.get(sport, min(old, profile.long))
                    objective = any(d.code == "OBJECTIVE_DISTANCE_FRACTION_AND_SAFETY_BOUNDS" for d in t.decisions)
                    candidate = min(profile.long, safety, prior + step)
                    if not objective or intent.phase == "BASE":
                        candidate = min(old, candidate)
                    limit = min(limit, remaining - reserve)
                    why = "LONG"
                    # A shorter trailing median cannot justify a sudden cut
                    # from a previously prescribed long on a normal build week.
                    if unsupported or candidate < min(old, prior):
                        candidate = old
                        why = "FREQUENCY" if unsupported else "CONTINUITY"
                else:
                    # Preserve the swim builder's CSS/phase/role ceiling.
                    candidate = profile.ordinary if profile.ordinary is not None else old
                    if long_target is not None:
                        candidate = min(candidate, long_target)
                    if sport != "swimming":
                        safety = config.long_run_safety_cap_minutes if sport == "running" else config.long_bike_safety_cap_minutes
                        candidate = min(candidate, safety)
                    if sport == "swimming":
                        candidate = min(candidate, old)
                    limit = min(limit, remaining // left)
                    why = "ORDINARY"
                if candidate < floor or old < floor:
                    why = "CONFLICT"
                else:
                    target = min(candidate, max(old, limit))
                    if target > limit and why not in {"FREQUENCY", "CONTINUITY"}:
                        why = "HISTORY_GAP"
                    if target < candidate:
                        why = "FREQUENCY" if unsupported else "BOUND" if grow else "BUDGET"
                    if cap is not None and target > cap:
                        cap = target
                remaining -= target
                room += old - target
                if s.role.endswith("_LONG"):
                    long_target = target
            # A reduction after a previously extended long may still exceed
            # the old objective cap. Keep the more restrictive value.
            if cap is not None and target > cap:
                if s.role.endswith("_LONG"):
                    target = cap
            decision = reason("HYBRID_VOLUME_V1", "hybrid_volume.individualize",
                minutes=target, reference=old, basis=why, regular=profile.ordinary,
                weekly=profile.weekly, long=profile.long, active=profile.active_weeks,
                recent=profile.recent, frequency=profile.frequency, original_cap=t.cap_minutes,
                conflict=bool(reliable and not protected and conflict), as_of=config.as_of.isoformat())
            trace = t.model_copy(update={"cap_minutes": cap, "decisions": t.decisions + (decision,)})
            sessions[i] = s.model_copy(update={"target_duration_minutes": target, "progression": trace})
    return intent.model_copy(update={"session_intents": tuple(sessions)})
