"""Explicit, bounded execution and demo-specific engineering assumptions."""

from pydantic import Field, model_validator

from .contracts import AnalysisRequest, Contract
from .version import ENGINE_VERSION


class Policy(Contract):
    max_agents: int = Field(default=6, ge=1, le=12)
    max_tool_calls: int = Field(default=6, ge=1, le=20)
    max_tools_per_agent: int = Field(default=1, ge=1, le=5)
    max_elapsed_s: float = Field(default=5.0, gt=0, le=60)
    max_age_s: float = Field(default=60.0, ge=0)
    future_tolerance_s: float = Field(default=5.0, ge=0)
    max_gap_s: float = Field(default=5.0, gt=0)
    max_window_s: float = Field(default=3600.0, gt=0)
    high_inlet_c: float = 27.0
    temperature_rise_c: float = Field(default=1.0, gt=0)
    fan_error_pct: float = Field(default=10.0, gt=0, le=100)
    min_airflow_efficiency: float = Field(default=0.8, gt=0, le=1)
    min_cooling_efficiency: float = Field(default=0.8, gt=0, le=1)
    load_increase_kw: float = Field(default=1.0, gt=0)
    sensor_disagreement_c: float = Field(default=2.0, gt=0)
    fan_variation_pct: float = Field(default=25.0, gt=0, le=100)
    nominal_airflow_m3s: float = Field(default=2.5, gt=0)
    nominal_cooling_kw: float = Field(default=10.0, gt=0)
    # Rules added in engines 0.7.0 to 0.13.0. None (False for the boolean rules)
    # switches a rule off: that is how
    # records from older engines replay exactly (see replay_policy). Thresholds and how they were
    # measured: docs/THESIS_CONCLUSION.md.
    max_unchanged_s: float | None = Field(default=60.0, gt=0)
    unchanged_companion_c: float = Field(default=0.25, gt=0)
    # The companion must also move this many of the data's smallest observed steps, so
    # coarse (0.5 or 1 °C) sensors in a steady room are not called frozen.
    unchanged_step_factor: float | None = Field(default=3.0, gt=0)
    capacity_use_ratio: float | None = Field(default=0.7, gt=0, le=1)
    # Engine 0.9.0: the site's declared temperature sensor resolution, from the asset
    # configuration. The frozen-sensor rule then uses at least this step even when a
    # short window shows a finer one. None keeps the step the data shows.
    temperature_resolution_c: float | None = Field(default=None, gt=0, le=5)
    # Engine 0.10.0: a source that declares channels unmeasured still gets the inlet rise
    # and high-temperature rules on the channels it measures, as an anomaly with no cause.
    measured_only_anomaly: bool = True
    # Engine 0.11.0: when those rules find nothing, the report says so as its own calm
    # result ("nothing on the measured channels, partial coverage") instead of only
    # "insufficient data". Needs measured_only_anomaly.
    partial_clear: bool = True
    # Engine 0.12.0 (system audit, findings 2 and 3): what a calm result needs.
    # Without a reference sensor the inlet is checked against the supply air, and an inlet
    # that shows one value for the whole window cannot be confirmed working.
    inlet_without_reference: bool = True
    # A partial source's inlet below this is not a plausible data-centre inlet (the lowest
    # allowable inlet of any ASHRAE class is 5 °C).
    low_inlet_c: float | None = 5.0
    # Return minus supply air below this, on average: the air is not being cooled, or the
    # two sensors measure the same point.
    min_air_delta_c: float | None = Field(default=1.0, gt=0)
    # Neither "clear" nor the partial calm result for a shorter window: 60 s is the frozen
    # sensor limit, 30 samples the smallest window the API generates.
    min_clear_span_s: float | None = Field(default=60.0, gt=0)
    min_clear_samples: int | None = Field(default=30, ge=2)
    # Engine 0.13.0 (system audit, finding 11): nor for a longer window. The rise rule
    # compares the window's first and last third; over days a shorter change is averaged
    # away. 12 hours keeps the public building days (600 minute rows, under 10 hours).
    max_clear_span_s: float | None = Field(default=12 * 3600.0, gt=0)

    @model_validator(mode="after")
    def sane_window(self):
        if self.max_gap_s > self.max_window_s:
            raise ValueError("max_gap_s cannot exceed max_window_s")
        return self


# Fields the incident identity leaves out, so an incident keeps its identifier across
# engine versions and records written before these fields existed still validate.
IDENTITY_EXCLUDED = frozenset(
    {
        "max_unchanged_s",
        "unchanged_companion_c",
        "unchanged_step_factor",
        "capacity_use_ratio",
        "temperature_resolution_c",
        "measured_only_anomaly",
        "partial_clear",
        "inlet_without_reference",
        "low_inlet_c",
        "min_air_delta_c",
        "min_clear_span_s",
        "min_clear_samples",
        "max_clear_span_s",
    }
)
# Rules each older engine did not have; replaying its records switches them off.
_ENGINE_0130_OFF = {"max_clear_span_s": None}
_ENGINE_0120_OFF = {
    "inlet_without_reference": False,
    "low_inlet_c": None,
    "min_air_delta_c": None,
    "min_clear_span_s": None,
    "min_clear_samples": None,
    **_ENGINE_0130_OFF,
}
_RULES_OFF = {
    "0.12.0": _ENGINE_0130_OFF,
    "0.11.0": _ENGINE_0120_OFF,
    "0.10.0": {"partial_clear": False, **_ENGINE_0120_OFF},
    "0.9.0": {"measured_only_anomaly": False, "partial_clear": False, **_ENGINE_0120_OFF},
    "0.8.0": {
        "temperature_resolution_c": None,
        "measured_only_anomaly": False,
        "partial_clear": False,
        **_ENGINE_0120_OFF,
    },
    "0.7.0": {
        "unchanged_step_factor": None,
        "temperature_resolution_c": None,
        "measured_only_anomaly": False,
        "partial_clear": False,
        **_ENGINE_0120_OFF,
    },
    "0.6.1": {
        "max_unchanged_s": None,
        "unchanged_step_factor": None,
        "capacity_use_ratio": None,
        "temperature_resolution_c": None,
        "measured_only_anomaly": False,
        "partial_clear": False,
        **_ENGINE_0120_OFF,
    },
}
REPLAYABLE_ENGINE_VERSIONS = frozenset({ENGINE_VERSION, *_RULES_OFF})


def replay_policy(policy: Policy, engine_version: str) -> Policy:
    """The recorded policy, with rules newer than the recording engine switched off."""
    if engine_version not in REPLAYABLE_ENGINE_VERSIONS:
        raise ValueError(f"Engine {engine_version} records cannot be replayed by engine {ENGINE_VERSION}")
    return Policy.model_validate(policy.model_dump() | _RULES_OFF.get(engine_version, {}))


def default_policy(request: AnalysisRequest) -> Policy:
    return Policy(max_agents=12, max_tool_calls=12) if request.research is not None else Policy()
