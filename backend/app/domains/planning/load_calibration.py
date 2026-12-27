"""Optional read model. No budget or placement inputs are accepted by fit()."""
from collections import defaultdict
from datetime import date, timedelta
from uuid import UUID
from decimal import Decimal
from statistics import median

from .contracts import FrozenModel
from .prescribed_load import estimate_prescribed_load, rounded, VERSION as ESTIMATOR

VERSION = "LOAD_CALIBRATION_SHADOW_V1"
DIRECT = {"cycling": "cycling_power", "running": "running_pace", "swimming": "swimming_css"}


class Pair(FrozenModel):
    day: date
    available: date
    sport: str
    seconds: int
    actual_seconds: int
    estimate: Decimal
    observed: Decimal
    method: str
    observed_method: str
    quality: str
    observed_quality: str
    eligible: bool
    work: str | None = None


class History(FrozenModel):
    athlete_id: UUID
    cutoff: date
    planned: dict[str, int]
    pairs: tuple[Pair, ...]
    exclusions: dict[str, int]


class Fit(FrozenModel):
    training: int
    validation: int
    reason: str
    factor: Decimal | None = None
    original_error: Decimal | None = None
    adjusted_error: Decimal | None = None


def fit(history, sport):
    """Weekly median observed/predicted rate. Never optimize against a budget."""
    split = history.cutoff - timedelta(days=90)
    groups = defaultdict(list)
    for p in history.pairs:
        if (p.sport != sport or not p.eligible or sport not in DIRECT
                or p.method != DIRECT[sport] or p.observed_method != p.method
                or p.quality != "MEDIUM" or p.observed_quality not in {"high", "medium"}
                or not history.cutoff - timedelta(days=365) <= p.day <= p.available < history.cutoff
                or min(p.seconds, p.actual_seconds, p.estimate, p.observed) <= 0):
            continue
        if p.day < split <= p.available:
            continue
        # The split week never contributes to both sets.
        monday = p.day - timedelta(days=p.day.weekday())
        if monday < split <= monday + timedelta(days=6):
            continue
        groups[monday].append(p)
    train = [rows for day, rows in sorted(groups.items()) if day < split]
    test = [rows for day, rows in sorted(groups.items()) if day >= split]
    counts = dict(training=len(train), validation=len(test))
    if sport == "strength":
        return Fit(**counts, reason="RPE de fuerza sin equivalencia con resistencia")
    if min(len(train), len(test)) < 6:
        return Fit(**counts, reason="Faltan seis semanas comparables en cada periodo")
    if sum(map(len, groups.values())) != history.planned.get(sport):
        return Fit(**counts, reason="Muestra seleccionada o vínculos incompletos")

    rates = [median(p.observed * p.seconds / (p.estimate * p.actual_seconds) for p in rows)
             for rows in train]
    factor = median(rates)
    # Both halves must show the same direction. Do not refit on the holdout.
    middle = len(rates) // 2
    if any((median(part) - 1) * (factor - 1) <= 0 for part in (rates[:middle], rates[middle:])):
        return Fit(**counts, reason="Dirección inestable entre periodos de ajuste")

    def errors(multiplier):
        return [median(abs(p.observed - p.estimate * p.actual_seconds / p.seconds * multiplier)
                       for p in rows) for rows in test]

    before, after = errors(1), errors(factor)
    improved = all(a < b for a, b in zip(after, before, strict=True))
    return Fit(**counts, factor=factor if improved else None,
               original_error=rounded(median(before)), adjusted_error=rounded(median(after)),
               reason="Validación temporal favorable, solo observación" if improved
               else "Mejora no reproducida en todas las semanas de validación")


class SportReview(FrozenModel):
    sport: str
    budget: Decimal | None
    assigned: Decimal | None
    original: Decimal | None
    calibrated: Decimal | None
    difference: Decimal | None
    allocation_gap: Decimal | None
    prescription_gap: Decimal | None
    methods: tuple[str, ...]
    quality: str
    coverage: str
    planned: int
    verified: int
    historical_methods: tuple[str, ...]
    duration_effect: Decimal | None
    rate_effect: Decimal | None
    matched_work: int
    fit: Fit
    limitations: tuple[str, ...]


class CalibrationReview(FrozenModel):
    version: str = VERSION
    estimator: str = ESTIMATOR
    cutoff: date
    constructed: Decimal | None
    built_unassigned: Decimal | None
    constructed_partial: Decimal | None
    unassigned_partial: Decimal | None
    original: Decimal | None
    calibrated: Decimal | None
    competitions: int
    exclusions: dict[str, int]
    sports: tuple[SportReview, ...]


def review(history, weekly, measures, partial):
    rows = []
    for sport in (*DIRECT, "strength"):
        sessions = [s.prescribed_load_estimate for s in weekly.sessions if s.sport == sport]
        budget = measures.get((sport, "budget"))
        if not sessions and budget is None and not measures.get((sport, "estimated_built_unassigned")):
            continue
        assigned = measures.get((sport, "assigned")) if sessions else None
        original = (sum(s.value for s in sessions) if sessions and all(s.value is not None for s in sessions)
                    else None)
        methods = tuple(sorted({m for s in sessions for m in s.methods}))
        complete = bool(sessions) and all(s.coverage == "COMPLETE" for s in sessions)
        known = any(s.known_duration_seconds for s in sessions)
        quality = ("UNAVAILABLE" if not known else "MEDIUM" if all(s.quality == "MEDIUM" for s in sessions)
                   else "LOW")
        model = fit(history, sport)
        warnings = set()
        if any(s.algorithm_version != ESTIMATOR for s in sessions):
            warnings.add("Versión de estimador no comparable")
        if not complete:
            warnings.add("Cobertura parcial o sin entrenamiento evaluable")
        if any(s.estimated_duration_seconds for s in sessions):
            warnings.add("Duración estimada a partir de distancia")
        if any("duration" in m for m in methods):
            warnings.add("Aproximación solo por duración")
        if quality == "LOW":
            warnings.add("Confianza baja")
        if not sessions or methods != (DIRECT.get(sport),):
            warnings.add("Método fuera del ajuste directo")
        if any(s.unknown_steps for s in sessions):
            warnings.add("Hay pasos sin duración evaluable")
        calibrated = (rounded(original * model.factor)
                      if not warnings and model.factor and original is not None else None)
        pairs = [p for p in history.pairs if p.sport == sport]
        # Exact paired decomposition, only on the same supported method.
        comparable = [p for p in pairs if p.eligible and p.method == p.observed_method == DIRECT.get(sport)
                      and p.seconds > 0 and p.actual_seconds > 0]
        duration = [p.estimate * (p.actual_seconds - p.seconds) / p.seconds for p in comparable]
        residual = [p.observed - p.estimate - delta for p, delta in zip(comparable, duration, strict=True)]
        rows.append(SportReview(sport=sport, budget=budget, assigned=assigned, original=original,
            calibrated=calibrated, difference=calibrated-original if calibrated is not None else None,
            allocation_gap=assigned-budget if assigned is not None and budget is not None else None,
            prescription_gap=original-assigned if original is not None and assigned is not None else None,
            methods=methods, quality=quality, coverage="COMPLETE" if complete else "PARTIAL" if known else "UNAVAILABLE",
            planned=history.planned.get(sport, 0), verified=len(pairs),
            historical_methods=tuple(sorted({p.observed_method for p in pairs})),
            matched_work=sum(p.work is not None for p in pairs),
            duration_effect=rounded(median(duration)) if duration else None,
            rate_effect=rounded(median(residual)) if residual else None,
            fit=model, limitations=tuple(sorted(warnings))))
    # Constructed includes assigned. These views must never be added together.
    active = [r for r in rows if r.methods]
    total = (sum(r.calibrated for r in active) if active and weekly.coverage == "COMPLETE"
             and all(r.calibrated is not None for r in active) else None)
    return CalibrationReview(cutoff=history.cutoff, sports=tuple(rows), calibrated=total,
        original=weekly.prescribed_estimated_total if weekly.sessions else None,
        constructed_partial=partial.get("estimated_constructed"),
        unassigned_partial=partial.get("estimated_built_unassigned"),
        constructed=measures.get(("week", "estimated_constructed")) if weekly.sessions or measures.get(
            ("week", "estimated_built_unassigned")) is not None else None,
        built_unassigned=measures.get(("week", "estimated_built_unassigned")),
        competitions=weekly.competition_sessions, exclusions=history.exclusions)
