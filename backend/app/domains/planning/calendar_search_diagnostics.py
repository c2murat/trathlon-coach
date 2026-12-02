"""Private deterministic observation of the existing search, never a plan input."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator
from app.domains.planning.contracts import FrozenModel
from app.domains.planning.calendar_search_context import CalendarConstraintContext

VERSION = "0.8G.2E.1-calendar-search-diagnostics-6.2"
Count = Annotated[int, Field(strict=True, ge=0)]


class SearchCount(FrozenModel):
    reason: str
    count: Count


class SearchScoreTerm(FrozenModel):
    name: str
    value: Count


class CalendarSearchDiagnostics(FrozenModel):
    version: str = VERSION
    week_start: date
    attempt: Literal["direct", "complete_intent", "retained_week"]
    intended_training_sessions: Count | None
    input_unplaced_sessions: Count | None
    input_training_sessions: Count
    movable_sessions: Count
    fixed_sessions: Count
    boundary_context: Literal["UNDECLARED", "GENERATED_CALENDAR_SNAPSHOT"]
    supplied_neighbor_sessions: Count | None
    pair_policy_applied: bool
    domain_probes: Count
    domain_sizes: tuple[Count, ...]
    domain_rejections: tuple[SearchCount, ...]
    states_visited: Count
    branch_attempts: Count
    branch_rejections: tuple[SearchCount, ...]
    branch_assignments: Count
    complete_assignments_evaluated: Count
    node_limit: Count
    node_threshold_reached: bool
    limit_cutoffs: Count
    initial_seed_valid_in_model: bool | None
    input_quality: Literal["KNOWN_FOR_CHECKED_SCOPE", "INSUFFICIENT", "INVALID"]
    outcome: Literal["WITNESS_IN_CHECKED_MODEL", "NO_WITNESS_IN_CHECKED_MODEL", "NOT_EVALUATED"]
    termination: Literal["EXHAUSTED_CHECKED_MODEL", "NODE_LIMIT", "NO_MOVABLE_SESSIONS"]
    optimality: Literal["WITHIN_CHECKED_MODEL", "NOT_PROVEN", "NOT_EVALUATED"]
    global_feasibility: Literal["NOT_EVALUATED"] = "NOT_EVALUATED"
    assigned_movable_in_witness: Count | None
    score_terms: tuple[SearchScoreTerm, ...]
    tie_break_dates: tuple[date, ...]
    returned_calendar_changed: bool
    limitations: tuple[str, ...]
    notes: tuple[str, ...] = ()
    constraint_context: CalendarConstraintContext | None = None

    @model_validator(mode="after")
    def counter_units(self):
        if self.domain_probes != sum(self.domain_sizes) + sum(x.count for x in self.domain_rejections):
            raise ValueError("DOMAIN_COUNTER_PARTITION")
        if self.branch_attempts != self.branch_assignments + sum(x.count for x in self.branch_rejections):
            raise ValueError("BRANCH_COUNTER_PARTITION")
        if self.termination != "NO_MOVABLE_SESSIONS":
            if self.states_visited + self.limit_cutoffs != self.branch_assignments + 1:
                raise ValueError("SEARCH_ENTRY_COUNTER_PARTITION")
        if self.states_visited > self.node_limit or self.complete_assignments_evaluated > self.states_visited:
            raise ValueError("SEARCH_COUNTER_BOUNDS")
        return self


class CalendarSearchReport(FrozenModel):
    version: str = VERSION
    mode: Literal["SHADOW_NO_CALENDAR_EFFECT"] = "SHADOW_NO_CALENDAR_EFFECT"
    athlete_id: UUID
    context_fingerprint: str
    plan_fingerprint: str
    final_training_sessions: Count
    final_unplaced_sessions: Count | None
    attempts: tuple[CalendarSearchDiagnostics, ...]


_observer = ContextVar("calendar_search_observer", default=None)
_scope = ContextVar("calendar_search_scope", default={})


def current_observer():
    return _observer.get()


def current_scope():
    return _scope.get()


@contextmanager
def capture_calendar_search(*, boundary_context="UNDECLARED"):
    """Request-local capture; restore both tokens even when generation fails."""
    records = []
    token = _observer.set(records.append)
    scope_token = _scope.set({"boundary_context": boundary_context})
    try:
        yield records
    finally:
        _scope.reset(scope_token)
        _observer.reset(token)


@contextmanager
def search_attempt(attempt, intended, unplaced, notes=()):
    # No mutable global counters, no cross-request records and no retained plans.
    token = _scope.set({**_scope.get(), "attempt": attempt, "intended": intended,
                         "unplaced": unplaced, "notes": notes})
    try:
        yield
    finally:
        _scope.reset(token)
