"""Wire contracts. Bodies are validated as JSON so strict core tuples/dates stay valid."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, Field, model_validator

from ..assets import DEFAULT_ASSET, SITE_ASSET
from ..contracts import AnalysisRequest, Contract, Identifier, MeasurementChannel, TechnicalDocument
from ..dataset_intake.models import Channel
from ..dataset_intake.upload import MAX_UPLOAD_BYTES, MAX_WINDOW_ROWS, MIN_ROWS
from ..operating import OperatingConditions
from ..persistence.models import IncidentStatus, Outcome, Reason
from ..policy import Policy
from ..stream_experiment import Delivery
from ..telemetry import Scenario
from ..timezones import TIMEZONE_PATTERN

API_VERSION = "1.0"
APPLICATION_VERSION = "0.27.0"

# System audit, finding 4: a generated window runs on from its start, so a start near the
# ends of the calendar overflowed (500). Starts are kept to the years 2000-2099 (UTC).
EARLIEST_START = datetime(2000, 1, 1, tzinfo=UTC)
LATEST_START = datetime(2100, 1, 1, tzinfo=UTC)


def _start_in_range(value: datetime | None) -> datetime | None:
    if value is not None and not EARLIEST_START <= value < LATEST_START:
        raise ValueError("start must fall in the years 2000-2099 (UTC)")
    return value


GenerationStart = Annotated[
    AwareDatetime | None,
    AfterValidator(_start_in_range),
    Field(description="From 2000-01-01T00:00:00Z up to, not including, 2100-01-01T00:00:00Z."),
]


class AnalyzeBody(Contract):
    request: AnalysisRequest
    policy: Policy | None = None

    @model_validator(mode="after")
    def external_requires_intake(self):
        if self.request.window.source != "synthetic":
            raise ValueError("External telemetry requires the offline dataset intake review command")
        return self


class ScenarioBody(Contract):
    asset_id: str = Field(default=DEFAULT_ASSET, pattern=r"^[A-Za-z0-9_-]{1,100}$")
    scenario: Literal[
        "normal",
        "fan_loss",
        "sensor_bias",
        "sensor_missing",
        "load_surge",
        "cooling_loss",
        "airflow_restriction",
        "fan_mismatch",
        "communication_loss",
        "control_oscillation",
        "combined",
    ] = "normal"
    profile: Literal["core6", "mvp12"] = "mvp12"
    count: int = Field(default=120, ge=30, le=600)
    # System audit, finding 9: as the stream's seed, an integer JavaScript reads exactly.
    seed: int = Field(default=42, ge=-(2**53 - 1), le=2**53 - 1)
    start: GenerationStart = None
    documents: tuple[TechnicalDocument, ...] | None = Field(default=None, max_length=8)
    capture_history: bool = True
    conditions: OperatingConditions | None = None


class StatusBody(Contract):
    target: IncidentStatus
    expected_revision: int = Field(ge=1)
    reason: Reason
    # Required when closing: was the diagnosis right? Kept in the audit trail only.
    outcome: Outcome | None = None

    @model_validator(mode="after")
    def outcome_when_closing(self):
        if (self.target == IncidentStatus.CLOSED) != (self.outcome is not None):
            raise ValueError("Closing an incident requires a technician outcome, and only closing takes one")
        return self


class StreamBody(Contract):
    asset_id: str = Field(default=DEFAULT_ASSET, pattern=r"^[A-Za-z0-9_-]{1,100}$")
    scenario: Scenario = Scenario.NORMAL
    delivery: Delivery = "ordered"
    profile: Literal["core6", "mvp12"] = "mvp12"
    count: int = Field(default=120, ge=30, le=600)
    seed: int = Field(default=42, ge=-(2**53 - 1), le=2**53 - 1)
    start: GenerationStart = None
    conditions: OperatingConditions | None = None


class CSVBody(Contract):
    """A site CSV from the panel. The text is checked by the dataset intake validator."""

    # Application 0.25.0: the default site asset, so uploads stay apart from synthetic runs.
    asset_id: str = Field(default=SITE_ASSET, pattern=r"^[A-Za-z0-9_-]{1,100}$")
    csv: str = Field(min_length=1, max_length=MAX_UPLOAD_BYTES)
    timestamp_column: str = Field(min_length=1, max_length=100)
    channels: dict[MeasurementChannel, Channel] = Field(min_length=1, max_length=11)
    expected_interval_s: float = Field(default=1.0, gt=0, le=3600)
    count: int = Field(default=MAX_WINDOW_ROWS, ge=MIN_ROWS, le=MAX_WINDOW_ROWS)
    # Turkish site exports: semicolon columns with a decimal comma, and wall-clock times
    # without an offset read in the site's zone. Defaults keep the original format.
    delimiter: Literal[",", ";"] = ","
    decimal: Literal[".", ","] = "."
    timezone: str | None = Field(default=None, pattern=TIMEZONE_PATTERN, max_length=64)
    file_name: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def separators_differ(self):
        if self.delimiter == self.decimal:
            raise ValueError("A decimal comma needs semicolon-separated columns")
        return self


class ReplayBody(Contract):
    pass


class Page[Item: Contract](Contract):
    items: tuple[Item, ...]
    limit: int
    offset: int


class Health(Contract):
    status: Literal["ok"] = "ok"
    mode: Literal["simulation"] = "simulation"
    api_version: str = API_VERSION
    application_version: str = APPLICATION_VERSION


class Readiness(Health):
    database: Literal["ready"] = "ready"
    engine_version: str
    registered_agents: int
    active_agents: int


class FieldIssue(Contract):
    location: tuple[str | int, ...]
    code: str
    message: str


class ErrorDetail(Contract):
    code: str
    message: str
    issues: tuple[FieldIssue, ...] = ()


class ErrorEnvelope(Contract):
    request_id: Identifier
    error: ErrorDetail


class Principal(Contract):
    role: Literal["reader", "writer"]
    actor: Literal["api-reader", "api-writer"]


ResourceId = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")]
