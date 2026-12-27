"""Request-local controls and a fingerprinted receipt. No global policy changes."""
from typing import Literal

from pydantic import Field, model_validator

from .contracts import FrozenModel, PlanningPreferences, context_fingerprint
from .distribution_review import Brick, PATTERNS, SPORTS
from .calendar_coordination import session_references
from .session_planning import SessionPlanningConfig
from .recovery import RecoveryConfig

Mode = Literal["classic", "v5", "optimized"]


class EngineChoice(FrozenModel):
    mode: Mode
    fixed_run: bool = False
    fixed_bike: bool = False

    def locks(self, preferences):
        result = {}
        for role, fixed, day in (
            ("RUN_LONG", self.fixed_run, preferences.preferred_long_run_day),
            ("BIKE_LONG", self.fixed_bike, preferences.preferred_long_bike_day),
        ):
            if fixed:
                if day is None or day in preferences.preferred_rest_days or not any(
                    s.weekday == day and s.max_sessions and s.available_minutes for s in preferences.availability_slots
                ):
                    raise ValueError("FIXED_LONG_UNAVAILABLE")
                result[role] = day
        return result


class FixedClassic(SessionPlanningConfig):
    fixed_days: dict[str, int]


class FixedV5(RecoveryConfig):
    fixed_days: dict[str, int]


class EngineReceipt(FrozenModel):
    version: Literal["CONTROLLED_V1"] = "CONTROLLED_V1"
    choice: EngineChoice
    effective: Mode
    volume: Literal["LEGACY","HYBRID_VOLUME_V5"]
    preferences: PlanningPreferences
    baseline: str
    reasons: tuple[str, ...] = ()
    comparison: dict = Field(default_factory=dict)
    bricks: tuple[Brick, ...] = ()

    @model_validator(mode="after")
    def consistent(self):
        if self.choice.mode != self.effective and not (
            self.choice.mode == "optimized" and self.effective == "v5" and self.reasons
        ):
            raise ValueError("ENGINE_MODE_MISMATCH")
        if (self.volume == "LEGACY") != (self.effective == "classic"):
            raise ValueError("ENGINE_VOLUME_MISMATCH")
        if self.effective == "optimized":
            if self.reasons or not self.comparison:
                raise ValueError("CALENDAR_NOT_ELIGIBLE")
        elif self.bricks:
            raise ValueError("UNSELECTED_BRICKS")
        return self


def verify_receipt(artifact):
    """Check assignments against the exact saved snapshot, also on acceptance."""
    from types import SimpleNamespace
    receipt = artifact.engine
    if receipt is None:
        return
    prefs = receipt.preferences
    locks = receipt.choice.locks(prefs)
    slots = {s.weekday:s for s in prefs.availability_slots}
    goals = {g.competition_goal_id:g for g in artifact.goals}
    days = {}
    context = SimpleNamespace(fingerprint=artifact.context_fingerprint)
    if receipt.effective == "optimized":
        if set(receipt.comparison) != {str(w.week_start) for w in artifact.session_plan.weeks}:
            raise ValueError("INCOMPLETE_HORIZON")
        expected = tuple(Brick.model_validate(row["brick"]) for _,row in sorted(receipt.comparison.items())
                         if row["brick"])
        if receipt.bricks != expected:
            raise ValueError("INVALID_BRICK_BINDING")
    for week in artifact.session_plan.weeks:
        if receipt.effective == "optimized":
            items = receipt.comparison[str(week.week_start)]["items"]
            actual = sorted((ref,str(s.date),s.session_type.value,s.target_duration_minutes)
                            for ref,s in zip(session_references(week,context), week.sessions, strict=True))
            if actual != sorted((i["reference"],i["day"],i["role"],i["minutes"]) for i in items):
                raise ValueError("CANDIDATE_MISMATCH")
        if len(week.sessions) > prefs.max_sessions_per_week:
            raise ValueError("WEEKLY_LIMIT")
        for ref,s in zip(session_references(week,context), week.sessions, strict=True):
            if s.discipline == "competition":
                continue
            if s.session_type.value in locks and locks[s.session_type.value] != s.date.weekday():
                raise ValueError("FIXED_LONG_MOVED")
            days.setdefault(s.date, {})[ref] = s
    for day, group in days.items():
        slot = slots.get(day.weekday())
        if (not slot or len(group)>min(slot.max_sessions,prefs.max_sessions_per_day)
                or sum(s.target_duration_minutes or 0 for s in group.values())>slot.available_minutes
                or any(g.event_date==day for g in goals.values())):
            raise ValueError("INVALID_DAILY_CAPACITY")
    if len({b.day for b in receipt.bricks}) != len(receipt.bricks):
        raise ValueError("DUPLICATE_BRICK")
    for brick in receipt.bricks:
        group = days.get(brick.day,{})
        goal = goals.get(brick.goal)
        identity = context_fingerprint(dict(goal=str(brick.goal),day=str(brick.day),
                                            components=[p.reference for p in brick.components]))
        if (not goal or goal.priority=="C" or brick.day>=goal.event_date or brick.identity!=identity
                or brick.allocated is None or set(group)!={p.reference for p in brick.components}):
            raise ValueError("INVALID_BRICK_BINDING")
        pattern = tuple(p.sport for p in brick.components)
        route = tuple(SPORTS[s.sport] for s in sorted(goal.segments, key=lambda x:x.position))
        if (pattern not in PATTERNS.get(goal.category.lower(),())
                or not any(route[i:i+len(pattern)]==pattern for i in range(len(route)))):
            raise ValueError("BRICK_SPORT_MISMATCH")
        for p in brick.components:
            s = group[p.reference]
            if (brick.goal not in s.related_goal_ids or not s.flexible or
                    (p.sport,p.role,p.minutes,p.allocated)!=(s.discipline,s.session_type.value,s.target_duration_minutes,s.target_load)):
                raise ValueError("BRICK_PRESCRIPTION_MISMATCH")
