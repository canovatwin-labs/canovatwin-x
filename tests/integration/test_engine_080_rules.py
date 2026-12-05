"""Engine 0.8.0: the frozen-sensor rule follows the data's measurement step, and engine
0.7.0 records still replay exactly with the fixed threshold they were analysed with."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from canovatwin.analysis.quality import temperature_step_c, unchanged_metrics
from canovatwin.contracts import AnalysisRequest, ResearchInputs, TelemetryWindow
from canovatwin.history import HistoryService
from canovatwin.identity import incident_identifier
from canovatwin.knowledge import demo_documents
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.models import RecordedAnalysis
from canovatwin.persistence.sqlite import SQLiteRepository
from canovatwin.policy import Policy, replay_policy
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario

START = datetime(2026, 1, 1, tzinfo=UTC)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
TEMPERATURES = ("inlet_c", "reference_inlet_c")


def normal_case(seed, **conditions):
    return generate_operating_case(
        GenerationMetadata(
            scenario=Scenario.NORMAL,
            count=360,
            seed=seed,
            start=START,
            conditions=OperatingConditions(**conditions),
        )
    )


def rounded(window, resolution):
    return TelemetryWindow(
        asset_id=window.asset_id,
        samples=tuple(
            s.model_copy(update={f: round(getattr(s, f) / resolution) * resolution for f in TEMPERATURES})
            for s in window.samples
        ),
    )


def frozen(window, field, after=30):
    value = getattr(window.samples[after], field)
    return TelemetryWindow(
        asset_id=window.asset_id,
        samples=tuple(
            s.model_copy(update={field: value}) if i > after else s for i, s in enumerate(window.samples)
        ),
    )


def report(window, as_of, policy=None):
    request = AnalysisRequest(window=window, as_of=as_of, research=ResearchInputs(documents=demo_documents()))
    return Supervisor(policy).run(request).report


@pytest.mark.parametrize(
    ("resolution", "workload", "load", "seed"),
    [(0.5, "steady", 7.0, 0), (0.5, "batch", 4.2, 3), (1.0, "batch", 4.2, 0), (1.0, "cyclic", 7.0, 5)],
)
def test_coarse_sensors_in_a_normal_room_are_not_called_frozen(resolution, workload, load, seed):
    # The external review's case: normal runs with 0.5 or 1 °C sensors read as frozen.
    case = normal_case(seed, workload=workload, baseline_load_kw=load)
    window = rounded(case.window, resolution)
    fixed = report(window, case.observation_time, Policy(unchanged_step_factor=None))
    assert fixed.status == "insufficient_data"  # engine 0.7.0's fixed 0.25 °C threshold
    result = report(window, case.observation_time)
    assert result.status != "insufficient_data"
    assert not any(o.code.endswith("_UNCHANGED_S") for o in result.observations)


@pytest.mark.parametrize("field", TEMPERATURES)
def test_a_frozen_coarse_sensor_is_still_caught_when_the_room_moves(field):
    case = normal_case(1, workload="steady", baseline_load_kw=7.0)
    window = frozen(rounded(case.window, 0.5), field)
    result = report(window, case.observation_time)
    assert result.status == "insufficient_data"
    issue = next(o for o in result.observations if o.code.endswith("_UNCHANGED_S"))
    assert "en az 1,5 °C (ölçüm adımının 3 katı) değişti" in issue.message


def test_continuous_readings_keep_the_fixed_threshold_message():
    case = normal_case(0)
    result = report(frozen(case.window, "inlet_c"), case.observation_time)
    issue = next(o for o in result.observations if o.code == "QUALITY_INLET_UNCHANGED_S")
    assert "en az 0,25 °C değişti. Sensör donmuş olabilir." in issue.message


def test_measurement_step_is_the_coarsest_smallest_change():
    case = normal_case(0, baseline_load_kw=7.0)
    assert temperature_step_c(rounded(case.window, 0.5).samples) == pytest.approx(0.5)
    assert temperature_step_c(rounded(case.window, 0.1).samples) == pytest.approx(0.1)
    assert temperature_step_c(case.window.samples) < 0.01
    # A sensor that never changes says nothing about resolution; the other one decides.
    stuck = frozen(rounded(case.window, 1.0), "inlet_c", after=0)
    assert temperature_step_c(stuck.samples, ("inlet_c",)) == 0.0
    assert temperature_step_c(stuck.samples) == pytest.approx(1.0)
    gaps = tuple(
        s.model_copy(update={"reference_inlet_c": None}) if i % 2 else s
        for i, s in enumerate(rounded(case.window, 0.5).samples)
    )
    assert temperature_step_c(gaps) == pytest.approx(0.5)


def test_float_noise_in_rounded_readings_does_not_hide_a_change():
    # 0.1 °C readings: 3 steps can measure 0.29999999999999716 apart.
    case = normal_case(1, workload="steady", baseline_load_kw=7.0)
    window = frozen(rounded(case.window, 0.1), "inlet_c")
    metrics = unchanged_metrics(window.samples, Policy())
    fixed = unchanged_metrics(window.samples, Policy(unchanged_step_factor=None))
    assert metrics["inlet_unchanged_s"][0] >= fixed["inlet_unchanged_s"][0] >= 60
    assert metrics["temperature_step_c"] == (pytest.approx(0.1), "degC")
    assert "temperature_step_c" not in fixed


def test_step_factor_leaves_incident_identity_unchanged(request_factory):
    request = request_factory()
    assert incident_identifier(request, Policy(unchanged_step_factor=None)) == incident_identifier(
        request, Policy()
    )


def test_engine_070_records_replay_exactly(tmp_path):
    original = RecordedAnalysis.model_validate_json((FIXTURES / "engine_070_coarse_record.json").read_text())
    assert original.engine_version == "0.7.0"
    assert original.result.report.status == "insufficient_data"
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        service = HistoryService(repo)
        replay = service.replay(original.run_id)
        assert replay.matches and replay.differences == ()
        assert replay.record.policy.unchanged_step_factor is None
        assert service.replay(replay.record.run_id).matches
        fresh = service.analyze(original.request).result
        assert fresh.report.status != "insufficient_data"
        assert fresh.incident_id == original.result.incident_id


def test_engine_070_replay_switches_only_the_step_rule_off():
    policy = replay_policy(Policy(), "0.7.0")
    assert policy.unchanged_step_factor is None
    assert policy.max_unchanged_s == Policy().max_unchanged_s
    assert policy.capacity_use_ratio == Policy().capacity_use_ratio
    assert replay_policy(Policy(), "0.6.1").unchanged_step_factor is None
