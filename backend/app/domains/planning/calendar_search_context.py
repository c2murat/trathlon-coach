"""Internal evidence for the existing search; never an alternative scheduler.

References are input indices, not persistent workout/intent IDs. Fixed dates
remain blocked as a whole. Fixed/neighbor coordination belongs to block 6.4.
"""
from datetime import date, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.domains.planning.contracts import FrozenModel, context_fingerprint
from app.domains.planning.session_compatibility import daily_capacity, explicit_doubles

VERSION = "0.8G.2E.1-calendar-search-context-6.3"
SCORE_POLICY = "weekly-distribution-existing-lexicographic-v1"
Count = Annotated[int, Field(strict=True, ge=0)]


def score_term_names(context):
    """Names in the exact order of the existing score; no new priorities."""
    names = (("preferred_free_day_session_uses", "long_day_misses", "strength_adjacencies",
              "pre_event_rest_uses", "key_spacing_conflicts", "same_type_adjacencies", "long_adjacencies")
             if context.preferences.target_sessions_per_week is not None else
             ("strength_adjacencies", "rest_uses", "long_day_misses", "key_spacing_conflicts",
              "same_type_adjacencies", "long_adjacencies"))
    names += (("pairing_cost",) if explicit_doubles(context) else ())
    names += ("same_type_spacing", "sport_adjacencies", "similar_adjacencies")
    names += (("double_pairs",) if explicit_doubles(context) else ())
    return names + ("concentration",)


class CalendarRuleEvidence(FrozenModel):
    rule: str
    kind: Literal["HARD", "SOFT", "CONTEXT", "UNSUPPORTED"]
    status: Literal["SUPPORTED_BY_SEARCH", "NOT_APPLICABLE", "NOT_EVALUABLE", "UPSTREAM_ONLY", "INPUT_ONLY"]
    scope: str
    source: str


class InputDayOccupation(FrozenModel):
    day: date
    session_indices: tuple[Count, ...]
    fixed_indices: tuple[Count, ...]
    known_duration_minutes: Count
    unknown_duration_sessions: Count
    # Only the supplied input list; never a statement about all real activity.
    duration_complete_for_input: bool
    available_minutes: Count | None
    effective_daily_capacity: Count | None
    blocked_by_existing_fixed_policy: bool
    observations: tuple[str, ...] = ()

    @model_validator(mode="after")
    def partition(self):
        if len(set(self.session_indices)) != len(self.session_indices):
            raise ValueError("DUPLICATE_INPUT_SESSION_REFERENCE")
        if not set(self.fixed_indices) <= set(self.session_indices):
            raise ValueError("FIXED_REFERENCE_NOT_IN_DAY")
        if self.unknown_duration_sessions > len(self.session_indices):
            raise ValueError("UNKNOWN_DURATION_COUNT_EXCEEDS_INPUT")
        if self.duration_complete_for_input != (self.unknown_duration_sessions == 0):
            raise ValueError("INPUT_DURATION_COMPLETENESS_MISMATCH")
        return self


class CalendarConstraintContext(FrozenModel):
    version: str = VERSION
    athlete_id: UUID
    context_fingerprint: str
    input_week_fingerprint: str
    # Resolve references against the supplied immutable WeeklySessionPlan.
    session_count: Count
    movable_indices: tuple[Count, ...]
    fixed_indices: tuple[Count, ...]
    days: tuple[InputDayOccupation, ...]
    outside_week_indices: tuple[Count, ...]
    score_policy: str = SCORE_POLICY
    score_terms: tuple[str, ...]
    rules: tuple[CalendarRuleEvidence, ...]
    neighbor_coverage: Literal["UNKNOWN", "PARTIAL_GENERATED_SNAPSHOT"]
    limitations: tuple[str, ...]

    @model_validator(mode="after")
    def references(self):
        groups = (*self.movable_indices, *self.fixed_indices)
        if sorted(groups) != list(range(self.session_count)):
            raise ValueError("INPUT_LOCATION_PARTITION")
        located = [i for d in self.days for i in d.session_indices] + list(self.outside_week_indices)
        if sorted(located) != list(range(self.session_count)):
            raise ValueError("INPUT_DAY_PARTITION")
        if len({d.day for d in self.days}) != len(self.days):
            raise ValueError("DUPLICATE_INPUT_DAY")
        if any(set(d.fixed_indices) != (set(d.session_indices) & set(self.fixed_indices)) for d in self.days):
            raise ValueError("FIXED_DAY_REFERENCE_MISMATCH")
        return self


def build_calendar_constraint_context(week, context, config, *, generated_snapshot=False):
    """Describe the input and rule applicability without re-running predicates.

    Unknown duration remains unknown. Competition contributes one input session
    but no fabricated minutes. No database/activities or neighbor iterators are
    read. Duration is the effective prescription supplied to this search.
    """
    movable = tuple(i for i, s in enumerate(week.sessions) if s.flexible and s.discipline != "competition")
    fixed = tuple(i for i in range(len(week.sessions)) if i not in movable)
    slots = {s.weekday: s for s in context.preferences.availability_slots}
    events = {g.event_date for g in context.goals}
    dates = tuple(week.week_start + timedelta(days=i) for i in range((week.week_end-week.week_start).days+1))
    days = []
    for day in dates:
        indices = tuple(i for i, s in enumerate(week.sessions) if s.date == day)
        fixed_here = tuple(i for i in indices if i in fixed)
        unknown = sum(week.sessions[i].target_duration_minutes is None for i in indices)
        minutes = sum(week.sessions[i].target_duration_minutes for i in indices if week.sessions[i].target_duration_minutes is not None)
        slot = slots.get(day.weekday())
        capacity = daily_capacity(context, slot, config) if slot is not None else None
        observations = []
        if indices and slot is None:
            observations.append("INPUT_HAS_NO_TRAINING_SLOT_EVENT_POLICY_NOT_CERTIFIED")
        if slot is not None and minutes > slot.available_minutes:
            observations.append("INPUT_KNOWN_MINUTES_EXCEED_SLOT")
        if capacity is not None and len(indices) > capacity:
            observations.append("INPUT_SESSION_COUNT_EXCEEDS_TRAINING_CAPACITY")
        if unknown:
            observations.append("INPUT_DURATION_TOTAL_UNKNOWN")
        days.append(InputDayOccupation(day=day, session_indices=indices, fixed_indices=fixed_here,
            known_duration_minutes=minutes, unknown_duration_sessions=unknown,
            duration_complete_for_input=not unknown,
            available_minutes=slot.available_minutes if slot is not None else None,
            effective_daily_capacity=capacity,
            blocked_by_existing_fixed_policy=bool(fixed_here) or day in events,
            observations=tuple(observations)))
    rules = []
    searching = bool(movable)
    def rule(code, kind, status, scope, source):
        rules.append(CalendarRuleEvidence(rule=code, kind=kind, status=status, scope=scope, source=source))
    status = "SUPPORTED_BY_SEARCH" if searching else "NOT_APPLICABLE"
    for code in ("daily_availability", "daily_session_limit", "event_and_fixed_date_exclusion",
                 "pre_event_strength", "same_long_neighbor_spacing"):
        rule(code, "HARD", status, "movable_domains_and_branches_only", "weekly_distribution.distribute_week")
    unknown_movable = any(week.sessions[i].target_duration_minutes is None for i in movable)
    rule("daily_minutes", "HARD", "NOT_EVALUABLE" if unknown_movable else status,
         "known_prescription_minutes_only_legacy_zero_is_not_evidence", "SessionPrescription.target_duration_minutes")
    rule("pair_compatibility", "HARD", status if explicit_doubles(context) else "NOT_APPLICABLE",
         "explicit_double_policy_only", "session_compatibility.pair_cost")
    for code in ("weekly_capacity", "frequency_by_discipline", "assigned_load"):
        rule(code, "HARD", "UPSTREAM_ONLY", "not_revalidated_by_date_search", "weekly_intent/session_planning/weekly_budget")
    for name in score_term_names(context):
        rule(name, "SOFT", status, "movable_score_only", SCORE_POLICY)
    rule("session_priority", "CONTEXT", "INPUT_ONLY", "SessionPriority_is_not_a_new_score_weight", "SessionPrescription.priority")
    for code in ("fixed_content_validation", "adjacent_calendar_completeness", "intraday_windows_and_margins",
                 "explicit_brick", "planned_activity_link_identity"):
        rule(code, "UNSUPPORTED", "NOT_EVALUABLE", "not_checked_by_this_search", "block6-implementation-design")
    return CalendarConstraintContext(athlete_id=context.request.athlete_id,
        context_fingerprint=context.fingerprint, input_week_fingerprint=context_fingerprint(week.model_dump(mode="json")),
        session_count=len(week.sessions), movable_indices=movable, fixed_indices=fixed, days=tuple(days),
        outside_week_indices=tuple(i for i, s in enumerate(week.sessions) if s.date not in dates),
        score_terms=score_term_names(context), rules=tuple(rules),
        neighbor_coverage="PARTIAL_GENERATED_SNAPSHOT" if generated_snapshot else "UNKNOWN",
        limitations=("INPUT_INDICES_NOT_PERSISTENT_INTENT_IDS", "INPUT_LIST_NOT_COMPLETE_REAL_CALENDAR",
                     "FIXED_DATES_STILL_BLOCK_WHOLE_DAY", "NO_ACTIVITY_IMPORT_OR_DEDUPLICATION",
                     "NEIGHBOR_COORDINATION_DEFERRED_TO_6_4", "NO_NEW_SEEDS_PRUNING_OR_SELECTION"))
