"""Engine 0.7.0: frozen temperature sensors, cooling capacity at its limit, and exact
replay of engine 0.6.1 records with those rules switched off."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from canovatwin.analysis.checks import CAPACITY_CHECK, UNCHANGED_SENSOR_CHECK
from canovatwin.analysis.quality import unchanged_s
from canovatwin.contracts import AnalysisRequest, ResearchInputs, TelemetryWindow
from canovatwin.history import HistoryService
from canovatwin.identity import incident_identifier
from canovatwin.knowledge import demo_documents
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.errors import Conflict
from canovatwin.persistence.models import RecordedAnalysis
from canovatwin.persistence.sqlite import SQLiteRepository
from canovatwin.policy import Policy, replay_policy
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario, generate_case
from canovatwin.version import ENGINE_VERSION

START = datetime(2026, 1, 1, tzinfo=UTC)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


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


def report(window, as_of, policy=None):
    request = AnalysisRequest(window=window, as_of=as_of, research=ResearchInputs(documents=demo_documents()))
    return Supervisor(policy).run(request).report


def with_samples(window, update):
    return TelemetryWindow(
        asset_id=window.asset_id, samples=tuple(update(i, s) for i, s in enumerate(window.samples))
    )


@pytest.mark.parametrize(
    ("field", "code"),
    [("inlet_c", "QUALITY_INLET_UNCHANGED_S"), ("reference_inlet_c", "QUALITY_REFERENCE_INLET_UNCHANGED_S")],
)
@pytest.mark.parametrize("seed", [0, 7])
def test_frozen_temperature_sensor_is_a_quality_failure(field, code, seed):
    # The external review's case: a normal 360-sample window whose sensor stops at sample 30.
    case = normal_case(seed)
    value = getattr(case.window.samples[30], field)
    frozen = with_samples(case.window, lambda i, s: s.model_copy(update={field: value}) if i > 30 else s)
    assert report(case.window, case.observation_time).status == "clear"
    result = report(frozen, case.observation_time)
    assert result.status == "insufficient_data"
    issue = next(o for o in result.observations if o.code == code)
    assert "329 s boyunca hiç değişmedi" in issue.message and "donmuş" in issue.message
    assert result.next_checks == (UNCHANGED_SENSOR_CHECK,)


def test_coarse_sensors_in_a_steady_room_are_not_called_frozen():
    # 0.1 °C sensors repeat for minutes in a steady room; both move together, so no alarm.
    case = generate_case(Scenario.NORMAL, count=360, seed=0, start=START)
    rounded = with_samples(
        case.window,
        lambda i, s: s.model_copy(
            update={"inlet_c": round(s.inlet_c, 1), "reference_inlet_c": round(s.reference_inlet_c, 1)}
        ),
    )
    longest = max(
        unchanged_s(rounded.samples, "inlet_c", "inlet_c", 0.0),
        unchanged_s(rounded.samples, "reference_inlet_c", "reference_inlet_c", 0.0),
    )
    assert longest >= 60  # a plain duration rule would raise a false alarm here
    result = report(rounded, case.observation_time)
    assert not any(o.code.endswith("_UNCHANGED_S") for o in result.observations)


def test_unchanged_span_needs_the_companion_to_move():
    case = normal_case(0, baseline_load_kw=8.0)
    value = case.window.samples[0].inlet_c
    samples = with_samples(case.window, lambda i, s: s.model_copy(update={"inlet_c": value})).samples
    assert unchanged_s(samples, "inlet_c", "reference_inlet_c", 0.25) == 359
    assert unchanged_s(samples, "inlet_c", "reference_inlet_c", 50.0) == 0
    with_gap = tuple(s.model_copy(update={"inlet_c": None}) if i == 200 else s for i, s in enumerate(samples))
    assert unchanged_s(with_gap, "inlet_c", "reference_inlet_c", 0.25) == 199


def test_near_capacity_review_names_the_capacity_and_a_check():
    # 8 kW cyclic load: the review measured 15/20 "needs review" with no cause at all.
    case = normal_case(1, baseline_load_kw=8.0)
    result = report(case.window, case.observation_time)
    assert result.status == "needs_review" and result.hypotheses == ()
    capacity = next(o for o in result.observations if o.code == "COOLING_CAPACITY_LIMIT")
    assert capacity.message.startswith("Soğutma kapasitesi sınırda") and "oranı %78." in capacity.message
    assert result.next_checks == (CAPACITY_CHECK,)
    assert any("kapasitesine yaklaşmasıyla açıklanabilir" in text for text in result.limitations)
    assert not any("kök neden adayı üretemedi" in text for text in result.limitations)


def test_capacity_explains_an_anomaly_but_never_raises_one():
    # Seed 0 at 8 kW stays clear: the capacity note must not turn it into a review.
    case = normal_case(0, baseline_load_kw=8.0)
    result = report(case.window, case.observation_time)
    assert result.status == "clear" and result.observations == ()
    default = normal_case(0)
    assert not any(
        o.code == "COOLING_CAPACITY_LIMIT"
        for o in report(default.window, default.observation_time).observations
    )


def test_new_policy_fields_leave_incident_identity_unchanged(request_factory):
    request = request_factory()
    off = Policy(max_unchanged_s=None, capacity_use_ratio=None, unchanged_companion_c=1.0)
    assert incident_identifier(request, off) == incident_identifier(request, Policy())


@pytest.mark.parametrize(
    ("name", "status_now", "code_now"),
    [
        ("capacity", "needs_review", "COOLING_CAPACITY_LIMIT"),
        ("frozen", "insufficient_data", "QUALITY_INLET_UNCHANGED_S"),
    ],
)
def test_engine_061_records_replay_exactly(tmp_path, name, status_now, code_now):
    raw = (FIXTURES / f"engine_061_{name}_record.json").read_text()
    original = RecordedAnalysis.model_validate_json(raw)
    assert original.engine_version == "0.6.1" and ENGINE_VERSION == "0.10.0"
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        service = HistoryService(repo)
        replay = service.replay(original.run_id)
        assert replay.matches and replay.differences == ()
        assert replay.record.engine_version == ENGINE_VERSION
        assert (
            replay.record.policy.max_unchanged_s is None and replay.record.policy.capacity_use_ratio is None
        )
        assert service.replay(replay.record.run_id).matches
        # The same window analysed fresh gets the 0.7.0 rules.
        fresh = service.analyze(original.request).result.report
        assert fresh.status == status_now and code_now in {o.code for o in fresh.observations}
        assert fresh.incident_id == original.result.incident_id


def test_only_known_engines_replay():
    assert replay_policy(Policy(), ENGINE_VERSION) == Policy()
    assert replay_policy(Policy(), "0.6.1").max_unchanged_s is None
    with pytest.raises(ValueError, match="0.6.0"):
        replay_policy(Policy(), "0.6.0")


def test_a_replay_must_still_keep_the_recorded_policy(tmp_path):
    original = RecordedAnalysis.model_validate_json((FIXTURES / "engine_061_frozen_record.json").read_text())
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        replay = HistoryService(repo).replay(original.run_id).record
        tampered = replay.model_copy(update={"run_id": "RUN-tampered", "policy": Policy()})
        with pytest.raises(Conflict, match="original request and policy"):
            repo.save(tampered)


def test_incident_summaries_name_the_latest_cause(tmp_path):
    def request(scenario, load=4.2):
        case = generate_operating_case(
            GenerationMetadata(
                scenario=scenario,
                count=360,
                seed=1,
                start=START,
                conditions=OperatingConditions(baseline_load_kw=load),
            )
        )
        return AnalysisRequest(window=case.window, as_of=case.observation_time)

    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        service = HistoryService(repo)
        fan = service.analyze(request(Scenario.FAN_LOSS))
        missing = service.analyze(request(Scenario.SENSOR_MISSING))
        capacity = service.analyze(request(Scenario.NORMAL, load=8.0))
        clear = service.analyze(request(Scenario.NORMAL))
        summaries = {item.latest_run_id: item for item in repo.list_incidents()}
        assert (summaries[fan.run_id].latest_fault_code, summaries[fan.run_id].latest_capacity_limit) == (
            fan.result.report.hypotheses[0].fault_code,
            False,
        )
        assert summaries[missing.run_id].latest_report_status == "insufficient_data"
        assert summaries[missing.run_id].latest_fault_code == "FAULT_F03"
        assert summaries[capacity.run_id].latest_fault_code is None
        assert summaries[capacity.run_id].latest_capacity_limit is True
        assert summaries[clear.run_id].latest_fault_code is None
        assert summaries[clear.run_id].latest_capacity_limit is False
        assert repo.get_incident(capacity.result.incident_id) == summaries[capacity.run_id]
