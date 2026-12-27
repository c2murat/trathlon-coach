from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field
from app.domains.planning.load_calibration import CalibrationReview

Number = Decimal | int | None


class EvaluationSummary(BaseModel):
    weeks: int
    phases: list[str]
    planned: int | None
    constructed: int | None
    assigned: int
    unassigned: int | None
    week_starts: list[str]


class EvaluationDiscipline(BaseModel):
    sport: str
    expected: Number
    assigned: Number
    constructed: Number
    comparable_volume_minutes: Number


class EvaluationLoad(BaseModel):
    budget: Number
    assigned: Number
    estimated: Number
    quality: str | None = None
    coverage: str | None = None
    methods: list[str] = []
    unit: str = "puntos de carga"


class EvaluationDifference(BaseModel):
    name: str
    value: Number
    coverage: str


class EvaluationNotice(BaseModel):
    code: str
    text: str
    category: str
    severity: str | None


class DurationDecision(BaseModel):
    role: str
    explanation: str


class EvaluationWeek(BaseModel):
    distribution: dict | None = Field(default=None, exclude_if=lambda value: value is None)
    calibration: CalibrationReview | None = Field(default=None, exclude_if=lambda value: value is None)
    duration_decisions: list[DurationDecision] = []
    start: str
    end: str
    phase: str | None = None
    habitual_sessions: int | None = None
    horizon_days: int | None = None
    planned: Number
    constructed: Number
    assigned: Number
    unassigned: Number
    duration_minutes: Number
    disciplines: list[EvaluationDiscipline]
    load: EvaluationLoad
    differences: list[EvaluationDifference]
    notices: list[EvaluationNotice]
    limitations: list[str]
    load_note: str


class PlanningEvaluationResponse(BaseModel):
    stored_policy: str | None = None
    server_policy: str | None = None
    automatic_frequency: bool | None = None
    status: Literal["DISABLED","AVAILABLE","PARTIAL","UNAVAILABLE","ERROR"]
    fingerprint: str | None = None
    summary: EvaluationSummary | None = None
    week: EvaluationWeek | None = None
    message: str
