"""V2, V3 and V4 of the optional volume policy. All inputs are scoped to one planning request."""
from statistics import median, median_low

from .contracts import FrozenModel
from .hybrid_volume import HybridVolumeConfig, individualize
from .weekly_intent import reason


class WeekSample(FrozenModel):
    age: int
    minutes: int
    longest: int
    frequency: int


class Horizon(FrozenModel):
    sport: str
    weeks: tuple[WeekSample, ...]


class MultiVolumeConfig(HybridVolumeConfig):
    horizons: tuple[Horizon, ...]


class ProgressiveVolumeConfig(MultiVolumeConfig):
    policy: str = "HYBRID_VOLUME_V4"


class ContinuityHorizon(Horizon):
    last: int | None
    anchor: int | None
    gap_before_return: bool
    time_only: int
    counts: tuple[int, ...]
    anchored: tuple[WeekSample, ...]


def _continuity(observations):
    # Anchor on the last completed activity. A quiet day cannot rotate a
    # large session into another bucket or remove a low-volume week.
    ages = sorted({age for age, _, _ in observations})
    last = ages[0] if ages else None
    # Prefer the last distance-backed observation within the same trailing
    # week of evidence. A newer time-only ride is part of an unfinished
    # week: it supports continuity but cannot rotate four complete weeks.
    anchor = min((age for age, _, missing in observations
                  if not missing and age - last < 7), default=last)
    buckets = {}
    returning = False
    for a, b in zip(ages, ages[1:]):
        if a - last >= 28:
            break
        if b - a > 28:
            returning = True
            break
    for age, minutes, _ in observations:
        if 0 <= age - anchor < 28:
            buckets.setdefault((age - anchor)//7, []).append(minutes)
    return dict(last=last, anchor=anchor, gap_before_return=returning,
        time_only=sum(missing for age, _, missing in observations if age - anchor < 28),
        counts=tuple(sum(age <= n for age, _, _ in observations) for n in (7,28,90,180,365)),
        anchored=tuple(WeekSample(age=(i+1)*7, minutes=sum(v), longest=max(v), frequency=len(v))
                       for i,v in sorted(buckets.items())))


def with_horizons(config, rows, *, continuity=False, progressive=False, recovery=False):
    """Keep complete seven-day buckets anchored to the day before planning.

    The oldest partial bucket in each window is excluded from weekly comparisons.
    No synthetic zero for a bucket with no usable records.
    """
    progressive = progressive or recovery
    continuity = continuity or progressive
    horizons = []
    for profile in config.profiles:
        buckets = {}
        observations = []
        for r in rows:
            age = (config.as_of - r.local_date).days
            missing = r.distance is None or r.distance == 0
            if (r.sport == profile.sport and 1 <= age <= 365 and not r.commute
                    and r.duration and r.duration >= 60 and (
                        (r.distance and r.distance > 0) or
                        (continuity and profile.sport == "cycling" and missing))):
                observations.append((age, int(r.duration // 60), missing))
                end = ((age - 1) // 7 + 1) * 7
                if end <= 365:
                    buckets.setdefault(end, []).append(int(r.duration // 60))
        model = ContinuityHorizon if continuity else Horizon
        extra = _continuity(observations) if continuity else {}
        horizons.append(model(sport=profile.sport, **extra, weeks=tuple(
            WeekSample(age=end, minutes=sum(values), longest=max(values), frequency=len(values))
            for end, values in sorted(buckets.items()))))
    config_type = ProgressiveVolumeConfig if progressive else MultiVolumeConfig
    if recovery:
        from .recovery import RecoveryConfig
        config_type = RecoveryConfig
    return config_type(**config.model_dump(), horizons=tuple(horizons))


def _median(weeks, field):
    return median_low(getattr(w, field) for w in weeks) if weeks else None


def _evidence(horizon, count):
    weeks = horizon.weeks
    recent = [w for w in weeks if w.age <= 28]
    matched = [w for w in weeks if w.frequency >= count]
    medium = [w for w in matched if w.age <= 90]
    prior = [w for w in matched if 90 < w.age <= 180]
    older = [w for w in matched if w.age > 180]
    # Two recent examples require independent replication in both older bands.
    # Never pool overlapping windows or progress on distant experience alone.
    support = []
    if len(medium) >= 3:
        support = [medium]
        if len(prior) >= 3:
            support.append(prior)
    elif len(medium) >= 2 and len(prior) >= 3 and len(older) >= 3:
        # A year-old duration is not a present-day target or ceiling. Only
        # corroborate the occurrence of this frequency in a separate band.
        support = [medium, prior]
    return dict(
        active=len(recent), recent=any(w.age == 7 for w in recent),
        weekly=_median(recent, "minutes"), frequency=_median(recent, "frequency"),
        long=_median(recent, "longest"), requested=count,
        matches90=len(medium), matches180=len(prior), matches365=len(older),
        medium=_median(medium, "minutes"), prior=_median(prior, "minutes"),
        older=_median(older, "minutes"),
        supported=min((_median(group, "minutes") for group in support), default=None),
        supported_long=min((_median(group, "longest") for group in support), default=None))


def continuity_bounds(horizon, facts, floor):
    weeks = horizon.anchored
    last = horizon.last
    weekly = _median(weeks, "minutes")
    longest = _median(weeks, "longest")
    # With all four weeks represented, both central observations have
    # independent support on either side. Use both, excluding the extremes.
    if len(weeks) == 4:
        weekly = int(median(w.minutes for w in weeks))
        longest = int(median(w.longest for w in weeks))
    count = facts["requested"]
    if last is None:
        state = "UNKNOWN"
    elif last > 28:
        state = "STALE"
    elif len(weeks) < 3:
        state = "RETURN" if horizon.gap_before_return else "SPARSE"
    elif last > 7:
        state = "GAP"
    elif facts["supported"] is not None and weekly > facts["supported"]:
        state = "DIVERGENT"
    else:
        state = "STABLE"
    # Insufficient observations cannot justify restoring a larger default.
    if state in {"UNKNOWN", "STALE"}:
        weekly, longest = floor * count, floor
    elif len(weeks) == 1:
        # A single outing cannot establish a typical long or weekly total.
        weekly, longest = floor * count, floor
    elif state in {"RETURN", "SPARSE"}:
        weekly = min(weekly, weeks[0].minutes)
        longest = min(longest, weeks[0].longest)
    return dict(state=state, last=last, anchor=horizon.anchor, time_only=horizon.time_only,
                anchored_active=len(weeks), anchored_weekly=weekly, anchored_long=longest,
                **{f"days{n}":v for n,v in zip((7,28,90,180,365),horizon.counts)})


def _split(sessions, allowance, long_limit, floor, habitual):
    """Reserve each minimum, then the long, then share remaining time across roles."""
    long = next((i for i, s in enumerate(sessions) if s.role.endswith("_LONG")), None)
    missing = max(0, habitual - len(sessions))
    remaining = max(allowance, floor * (len(sessions) + missing))
    targets = {}
    if long is not None:
        targets[long] = max(floor, min(long_limit, remaining - floor * (len(sessions) + missing - 1)))
        remaining -= targets[long]
    elif missing and sessions[0].sport != "swimming":
        # A dropped long in taper does not free its time for quality work.
        remaining -= min(long_limit, remaining - floor * (len(sessions) + missing - 1))
        missing -= 1
    # Short roles relinquish time first. No scaling of all legacy sessions.
    others = sorted((i for i in range(len(sessions)) if i != long),
                    key=lambda i: sessions[i].target_duration_minutes)
    for left, i in zip(range(len(others), 0, -1), others):
        targets[i] = min(sessions[i].target_duration_minutes, remaining // (left + missing))
        remaining -= targets[i]
    return targets


def _project(horizon, facts, group, habitual, floor, step, blocks, week, phase,
             adjustments, protected, has_goal):
    """Distribute only the evidenced margin. Future blocks are conditional."""
    base, long = facts["anchored_weekly"], facts["anchored_long"]
    count = max(1, facts["requested"])
    matched = [w for w in horizon.weeks if w.frequency >= count]
    recent = [w for w in matched if w.age <= 90]
    prior = [w for w in matched if 90 < w.age <= 180]
    ceiling, long_ceiling = base, long
    # Keep V2 replication requirements. With two recent samples require
    # independent support in both older bands, then use both central values.
    if (has_goal and facts["supported"] is not None and facts["state"] in {"STABLE", "GAP"}
            and len(prior) >= 3):
        ceiling = max(base, min(int(median(w.minutes for w in recent)), facts["prior"]))
        long_ceiling = max(long, min(int(median(w.longest for w in recent)), _median(prior, "longest")))
    elif has_goal and facts["supported"] and facts["state"] == "STABLE":
        ceiling = max(base, facts["supported"])
        long_ceiling = max(long, facts["supported_long"])
    # Spread one existing step across the two transitions of a 3+1 cycle.
    # No extra step for the specific/maintenance bridge or the deload.
    bridge = phase in {"SPECIFIC", "MAINTENANCE"}
    deload = "DELOAD" in adjustments
    hold = protected and not (bridge and not adjustments.intersection(
        {"RECOVERY", "STATUS_MODERATION", "AVAILABILITY_CAP", "TAPER"}))
    delay = int(facts["state"] == "GAP")
    transitions = 2 * (blocks - delay) + (0 if bridge else min(week, 2))
    margin = 0 if hold else min(ceiling - base, step * max(0, transitions) // 2)
    if bridge:
        # Keep the last developed level through a phase transition.
        margin = min(margin, step * max(0, blocks - delay))
    allowance = base + margin
    start = min(long, max(floor, base - floor * (count - 1)))
    # Reserve the original complementary work, then share growth by role.
    # For long-bearing disciplines develop two components: long and
    # complementary volume. The latter is then divided between its roles.
    limit = min(long_ceiling, start + margin // min(count, 2))
    level = 0
    if (not (hold or deload) and blocks >= delay and facts["state"] in {"STABLE", "GAP"}
            and has_goal and facts["supported"]):
        if phase == "SPECIFIC":
            level = 2
        elif phase == "BUILD":
            level = min(2, 1 + week)
        elif phase == "BASE" and margin:
            level = 1
    facts.update(projected_ceiling=ceiling, long_ceiling=long_ceiling, stage=level,
                 block_week=week + 1, margin=margin, has_goal=has_goal, hold=hold)
    return allowance, limit, _split(group, allowance, limit, floor, habitual)


def apply_horizons(context, budget, intent, config, previous_long, blocks, block_week=0):
    if config.athlete_id != intent.athlete_id or config.as_of != context.request.planning_date:
        raise ValueError("HYBRID_HISTORY_SCOPE_MISMATCH")
    adjustments = {a.code for a in budget.adjustments}
    deload = "DELOAD" in adjustments
    normal = (budget.available_days_in_horizon == 7 and not budget.competition_goal_ids
              and not budget.competition_reserved_capacity
              and all(p.phase.value in {"BASE", "BUILD", "SPECIFIC"} for p in budget.phase_exposure)
              and not adjustments.intersection({"STATUS_MODERATION", "AVAILABILITY_CAP", "RECOVERY", "TAPER"}))
    loading = (normal and "PROGRESSION" in adjustments and budget.baseline_load
               and budget.target_load and budget.target_load >= budget.baseline_load)
    steps = {"running": config.long_run_progression_minutes, "cycling": config.long_bike_progression_minutes,
             "swimming": config.swim_progression_minutes}
    # Keep V1's permission to exceed defaults for established frequencies.
    # Its historical medians included empty weeks, so never inherit its cuts.
    permissions = individualize(context, budget, intent, config, previous_long).session_intents
    result = list(intent.session_intents)
    for horizon in config.horizons:
        sport = horizon.sport
        indices = [i for i, s in enumerate(result) if s.sport == sport]
        if not indices:
            continue
        group = [result[i].model_copy(update={"target_duration_minutes": max(
            result[i].target_duration_minutes, permissions[i].target_duration_minutes)}) for i in indices]
        habitual = (context.preferences.discipline_sessions_per_week or {}).get(sport, len(group))
        facts = _evidence(horizon, max(habitual, len(group)))
        reliable = facts["recent"] and facts["active"] >= 3
        floor = config.minimum_session_minutes
        allowance = facts["weekly"]
        long_limit = facts["long"]
        v3 = isinstance(horizon, ContinuityHorizon)
        if v3:
            bounds = continuity_bounds(horizon, facts, floor)
            facts.update(bounds)
            allowance, long_limit = bounds["anchored_weekly"], bounds["anchored_long"]
            reliable = True
            # A missing week freezes growth, including old V1 permissions.
            if bounds["state"] != "STABLE":
                group = [result[i] for i in indices]
        v4 = isinstance(config, ProgressiveVolumeConfig)
        if v4:
            leg = {"running":"run", "cycling":"bike", "swimming":"swim"}[sport]
            has_goal = any(g.event_date >= budget.week_start and any(
                s.sport == leg and s.distance_m for s in g.segments) for g in context.goals)
            constrained = (budget.available_days_in_horizon != 7 or bool(budget.competition_goal_ids)
                           or bool(budget.competition_reserved_capacity))
            allowance, long_limit, targets = _project(
                horizon, facts, group, habitual, floor, steps[sport], blocks, block_week,
                intent.phase, adjustments, not normal, has_goal and not constrained)
            facts["steady_long"] = deload or any(
                s.role.endswith(("_INTERVAL", "_THRESHOLD", "_TEMPO")) for s in group)
        elif reliable:
            # A completed loading block provides at most one existing discipline
            # step. The history ceiling is never extrapolated into the future.
            if (facts["supported"] is not None and (loading or deload)
                    and (not v3 or facts["state"] == "STABLE")):
                increment = blocks * steps[sport]
                allowance = max(allowance, min(allowance + increment, facts["supported"]))
                long_limit = max(long_limit, min(long_limit + increment, facts["supported_long"]))
            targets = _split(group, allowance, long_limit, floor, habitual)
        for j, i in enumerate(indices):
            s = result[i]
            old = s.target_duration_minutes
            target = min(group[j].target_duration_minutes, targets[j]) if reliable else old
            # The original candidate already includes availability, objective,
            # prior + step, discharge and taper. Never undo those restrictions.
            is_long = s.role.endswith("_LONG")
            trace = s.progression
            if target > old:
                trace = trace.model_copy(update={"cap_minutes": permissions[i].progression.cap_minutes})
            if is_long and trace.cap_minutes is not None:
                target = min(target, trace.cap_minutes)
            if getattr(config, "policy", None) == "HYBRID_VOLUME_V5" and s.role.endswith("_RECOVERY"):
                target = config.minimum_session_minutes
            decision = reason(config.policy if v4 else "HYBRID_VOLUME_V3" if v3 else "HYBRID_VOLUME_V2", "multi_volume.apply_horizons",
                **facts, as_of=config.as_of.isoformat(), block=blocks + 1, phase=s.phase if getattr(config, "policy", None) == "HYBRID_VOLUME_V5" else intent.phase,
                reliable=reliable, reference=old, minutes=target, allowance=allowance,
                long_limit=long_limit, previous=previous_long.get(sport) if is_long else None,
                deload=deload, protected=not normal, minimum=floor,
                actual_count=len(group), conflict=reliable and facts["requested"] * floor > allowance)
            result[i] = s.model_copy(update={"target_duration_minutes": target,
                "progression": trace.model_copy(update={"decisions": trace.decisions + (decision,)})})
    return intent.model_copy(update={"session_intents": tuple(result)})
