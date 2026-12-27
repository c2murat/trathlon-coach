"""Read-only, athlete-scoped observations for one preview. No activity matching."""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.application.execution_evidence import PrescribedCompletedEvidenceAssembler
from app.db.models import (
    ActivityLap, ActivityTrainingLoad, AthletePerformanceProfileVersion, CompletedActivity,
    ManualStrengthTrainingLoad, PlannedSessionActivityLink, PlannedSessionManualStrengthLink,
)
from app.domains.planning.load_calibration import DIRECT, History, Pair
from app.domains.planning.prescribed_load import _leaves, estimate_prescribed_load
from app.domains.training_load.methods import ALGORITHM_VERSION
from app.domains.manual_strength.calculators import ALGORITHM_VERSION as STRENGTH_VERSION


def valid_reference(activity, load, definition, profiles):
    field = {"running": "running_threshold_pace_seconds_per_km", "cycling": "cycling_ftp_watts",
             "swimming": "swimming_css_seconds_per_100m"}.get(activity.sport)
    profile = next((p for p in profiles if p.effective_from <= activity.start_at), None)
    if not field or not profile or max(profile.created_at, profile.updated_at) > activity.start_at:
        return False
    value = getattr(profile, field)
    if not value or not load.reference_value or Decimal(str(load.reference_value)) != value:
        return False
    if activity.sport == "cycling" and not activity.has_power_meter:
        return False
    return all(node.target and node.target.reference_value and Decimal(str(node.target.reference_value)) == value
               for node, _ in _leaves(definition.steps))


def history_for_preview(session, artifact, created_at):
    zone = ZoneInfo(artifact.timezone_name)
    cutoff = min(artifact.plan_start, created_at.astimezone(zone).date())
    if artifact.structural_planning:
        from datetime import date
        dates = [date.fromisoformat(v.value) for w in artifact.structural_planning.weeks
                 for s in w.intent.session_intents for d in s.progression.decisions
                 if d.code.startswith("HYBRID_VOLUME_") for v in d.inputs if v.name == "as_of"]
        cutoff = min([cutoff, *dates])
    return read_history(session, artifact.athlete_id, cutoff, zone)


def read_history(session, athlete, cutoff, zone):
    start = cutoff - timedelta(days=365)
    begin, end = (datetime.combine(d, time.min, zone) for d in (start, cutoff))
    batch = PrescribedCompletedEvidenceAssembler(session).assemble_range(
        athlete_profile_id=athlete, start_date=start, end_date_exclusive=cutoff)
    planned = Counter(p.sport for p, _ in batch.planned_rows if p.created_at < end)
    by_plan = defaultdict(list)
    uses = Counter()
    # Explicit records only. Never use the assembler's same-day strength inference.
    for model, column in ((PlannedSessionActivityLink, "completed_activity_id"),
                          (PlannedSessionManualStrengthLink, "manual_strength_session_id")):
        for link in session.scalars(select(model).where(model.athlete_profile_id == athlete, model.created_at < end)):
            key = (column, getattr(link, column))
            uses[key] += 1
            by_plan[link.planned_training_session_id].append((key, link))

    activities = {a.id: a for a in batch.activities}
    manual = {m.id: m for m in batch.manual_strength_sessions}
    loads = {r.completed_activity_id: r for r in session.scalars(select(ActivityTrainingLoad).where(
        ActivityTrainingLoad.completed_activity_id.in_(activities.keys()),
        ActivityTrainingLoad.algorithm_version == ALGORITHM_VERSION, ActivityTrainingLoad.calculated_at < end))}
    strength = {r.session_id: r for r in session.scalars(select(ManualStrengthTrainingLoad).where(
        ManualStrengthTrainingLoad.session_id.in_(manual.keys()),
        ManualStrengthTrainingLoad.algorithm_version == STRENGTH_VERSION, ManualStrengthTrainingLoad.calculated_at < end))}
    profiles = list(session.scalars(select(AthletePerformanceProfileVersion).where(
        AthletePerformanceProfileVersion.athlete_profile_id == athlete,
        AthletePerformanceProfileVersion.effective_from < end).order_by(
            AthletePerformanceProfileVersion.effective_from.desc())))
    lap_times = defaultdict(list)
    for aid, updated in session.execute(select(ActivityLap.completed_activity_id, ActivityLap.updated_at)
                                       .where(ActivityLap.completed_activity_id.in_(activities.keys()))):
        lap_times[aid].append(updated)
    # Parentage is not stored. Quarantine the entire local multisport day instead
    # of summing an umbrella activity with its legs, even across midnight.
    races = {p.scheduled_date for p, _ in batch.planned_rows if p.sport in {"competition", "multisport"}
             and p.created_at < end}
    for instant, elapsed in session.execute(select(CompletedActivity.start_at, CompletedActivity.elapsed_time_s)
            .where(CompletedActivity.athlete_id == athlete, CompletedActivity.sport == "multisport",
                   CompletedActivity.created_at < end, CompletedActivity.start_at < end,
                   CompletedActivity.start_at >= begin - timedelta(days=1))):
        races.add(instant.astimezone(zone).date())
        races.add((instant + timedelta(seconds=elapsed or 0)).astimezone(zone).date())

    excluded = Counter()
    pairs = []
    for (p, workout), facts in zip(batch.planned_rows, batch.sessions, strict=True):
        if p.created_at >= end:
            continue
        links = by_plan[p.id]
        if len(links) != 1 or uses[links[0][0]] != 1:
            excluded["Sin vínculo único"] += 1
            continue
        (column, aid), link = links[0]
        if link.match_source != "manual" or link.match_confidence != "high":
            excluded["Sin confirmación manual alta"] += 1
            continue
        is_manual = column == "manual_strength_session_id"
        source = (manual if is_manual else activities).get(aid)
        load = (strength if is_manual else loads).get(aid)
        if not source or not load or load.load_value is None or source.updated_at >= end:
            excluded["Sin carga disponible al corte"] += 1
            continue
        instant = source.started_at if is_manual else source.start_at
        day = instant.astimezone(zone).date()
        if (not begin <= instant < end or day in races or p.scheduled_date in races
                or p.sport != ("strength" if is_manual else source.sport)
                or not is_manual and (source.commute or source.flagged or source.sport not in DIRECT)):
            excluded["Fecha, disciplina, competición o sensor incompatible"] += 1
            continue
        if not workout or max(workout.updated_at, p.updated_at) >= instant:
            excluded["Prescripción previa sin verificar"] += 1
            continue
        definition = workout.parsed_definition()
        estimate = estimate_prescribed_load(definition)
        if not definition or definition.sport != p.sport or estimate.value is None or not estimate.known_duration_seconds:
            excluded["Workout no evaluable"] += 1
            continue
        seconds = source.duration_minutes * 60 if is_manual else load.duration_seconds
        if not seconds or seconds <= 0:
            excluded["Duración desconocida"] += 1
            continue
        available = max(instant, link.created_at, source.updated_at, load.calculated_at)
        target = facts.target_comparison if facts.source_activity_ids == (aid,) else None
        if target and lap_times[aid]:
            available = max(available, *lap_times[aid])
            if available >= end:
                excluded["Parciales posteriores al corte"] += 1
                continue
        valid = (not is_manual and source.moving_time_s == seconds and load.duration_seconds == seconds
                 and load.coverage == "complete" and load.unit == "load_points"
                 and not load.warnings and estimate.coverage == "COMPLETE"
                 and valid_reference(source, load, definition, profiles))
        pairs.append(Pair(day=day, available=available.astimezone(zone).date(), sport=p.sport,
            seconds=estimate.known_duration_seconds, actual_seconds=int(seconds), estimate=estimate.value,
            observed=Decimal(str(load.load_value)), method="+".join(estimate.methods), observed_method=load.method,
            quality=estimate.quality, observed_quality=load.quality or "none", eligible=valid,
            work=target.execution_relation.value if target else None))
    return History(athlete_id=athlete, cutoff=cutoff, planned=dict(planned), pairs=tuple(pairs), exclusions=dict(excluded))
