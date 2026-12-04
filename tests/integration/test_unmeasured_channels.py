"""A channel a site never measures is not a lost sensor (found on public LBNL AFDD data)."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from canovatwin.contracts import AnalysisRequest, FaultCode, TelemetryWindow
from canovatwin.evaluation.baseline import predict_threshold
from canovatwin.identity import incident_identifier
from canovatwin.policy import Policy
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario, generate_case

START = datetime(2026, 12, 1, tzinfo=UTC)
BUILDING = ("inlet_c", "reference_inlet_c", "humidity_pct", "fan_feedback_pct", "it_load_kw", "cooling_kw")


def building_window(*, drop_measured: str | None = None, declare=BUILDING) -> TelemetryWindow:
    """A normal window shaped like a building AHU: some channels simply do not exist."""
    case = generate_case(Scenario.NORMAL, count=60, seed=7, start=START)
    samples = []
    for index, sample in enumerate(case.window.samples):
        blank = dict.fromkeys(BUILDING)
        if drop_measured and index == 30:
            blank[drop_measured] = None
        samples.append(sample.model_copy(update=blank))
    return TelemetryWindow(
        source="declared_external", asset_id="ahu-1", samples=tuple(samples), unmeasured=declare
    )


def run(window: TelemetryWindow):
    return Supervisor().run(AnalysisRequest(window=window, as_of=window.samples[-1].timestamp))


def test_declared_unmeasured_channels_are_not_reported_as_sensor_loss():
    result = run(building_window())
    assert result.status == "completed"
    assert result.report.status == "insufficient_data"
    assert FaultCode.SENSOR_MISSING not in {h.fault_code for h in result.report.hypotheses}
    quality = next(o.payload for o in result.outputs if o.payload.kind == "quality")
    codes = {issue.code for issue in quality.issues}
    assert "QUALITY_UNMEASURED_CHANNELS" in codes
    assert "QUALITY_MISSING_VALUES" not in codes
    metrics = {e.metric: e.value for e in quality.evidence}
    assert metrics["missing_values"] == 0
    assert metrics["unmeasured_channels"] == len(BUILDING)


def test_a_measured_channel_that_drops_out_is_still_sensor_loss():
    result = run(building_window(drop_measured="supply_c"))
    assert result.report.status == "insufficient_data"
    assert FaultCode.SENSOR_MISSING in {h.fault_code for h in result.report.hypotheses}


def test_undeclared_missing_channels_keep_the_old_behaviour():
    result = run(building_window(declare=()))
    assert FaultCode.SENSOR_MISSING in {h.fault_code for h in result.report.hypotheses}


def test_unmeasured_channels_must_be_empty_unique_and_known():
    window = building_window()
    with pytest.raises(ValidationError, match="unmeasured"):
        TelemetryWindow.model_validate(window.model_dump() | {"unmeasured": ("supply_c",)})
    with pytest.raises(ValidationError, match="unmeasured"):
        TelemetryWindow.model_validate(window.model_dump() | {"unmeasured": ("inlet_c", "inlet_c")})
    with pytest.raises(ValidationError):
        TelemetryWindow.model_validate(window.model_dump() | {"unmeasured": ("power_kw",)})


def test_existing_windows_serialize_and_hash_exactly_as_before():
    case = generate_case(Scenario.FAN_LOSS, count=30, seed=3, start=START)
    request = AnalysisRequest(window=case.window, as_of=case.observation_time)
    assert "unmeasured" not in request.model_dump_json()
    declared = request.model_copy(update={"window": case.window.model_copy(update={"unmeasured": ()})})
    assert incident_identifier(declared, Policy()) == incident_identifier(request, Policy())


def test_threshold_baseline_abstains_on_unmeasured_channels_without_blaming_sensors():
    window = building_window()
    request = AnalysisRequest(window=window, as_of=window.samples[-1].timestamp)
    prediction = predict_threshold(request)
    assert prediction.status == "insufficient_data"
    assert prediction.predicted == ()
    undeclared = building_window(declare=())
    request = AnalysisRequest(window=undeclared, as_of=undeclared.samples[-1].timestamp)
    assert predict_threshold(request).predicted == (FaultCode.SENSOR_MISSING,)
