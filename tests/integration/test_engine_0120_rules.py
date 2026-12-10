"""Engine 0.12.0 (system audit, 10 December 2026, findings 2 and 3): a calm result needs a
window that can show one.

- A partial source whose inlet repeats one value while the supply air moves, or shows one
  value for the whole window, has an inlet that may be frozen: no calm result.
- An inlet below 5 °C (the lowest allowable data-centre inlet) or a return–supply
  difference below 1 °C is an anomaly on the measured channels.
- Neither "clear" nor the partial calm result is given for a window shorter than 60 s or
  with fewer than 30 samples; it stays "insufficient_data".

Engine 0.11.0 records replay exactly.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from canovatwin.contracts import PARTIAL_CLEAR, AnalysisRequest, TelemetryWindow
from canovatwin.coverage import CHANNELS
from canovatwin.history import HistoryService
from canovatwin.identity import incident_identifier
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.models import IncidentStatus, RecordedAnalysis
from canovatwin.persistence.sqlite import AUTO_REOPENED_REASON, SQLiteRepository
from canovatwin.policy import IDENTITY_EXCLUDED, REPLAYABLE_ENGINE_VERSIONS, Policy, replay_policy
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario
from canovatwin.version import ENGINE_VERSION

START = datetime(2026, 1, 1, tzinfo=UTC)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FOUR = ("inlet_c", "return_c", "supply_c", "it_load_kw")
NEW_RULES = (
    "inlet_without_reference",
    "low_inlet_c",
    "min_air_delta_c",
    "min_clear_span_s",
    "min_clear_samples",
)


def case(scenario=Scenario.NORMAL, seed=0, count=360):
    return generate_operating_case(
        GenerationMetadata(
            scenario=scenario, count=count, seed=seed, start=START, conditions=OperatingConditions()
        )
    )


def partial(window, measured=FOUR):
    unmeasured = tuple(name for name in CHANNELS if name not in measured)
    samples = tuple(s.model_copy(update=dict.fromkeys(unmeasured)) for s in window.samples)
    return TelemetryWindow(
        source="declared_external", asset_id=window.asset_id, samples=samples, unmeasured=unmeasured
    )


def changed(window, update):
    return window.model_copy(
        update={"samples": tuple(s.model_copy(update=update(i, s)) for i, s in enumerate(window.samples))}
    )


def run(window, policy=None):
    return Supervisor(policy).run(AnalysisRequest(window=window, as_of=window.samples[-1].timestamp))


def codes(report):
    return [o.code for o in report.observations]


def metric(result, observation):
    evidence = {e.evidence_id: e for e in result.evidence}
    return {evidence[i].metric: evidence[i].value for i in observation.evidence_ids}


def test_engine_version():
    assert ENGINE_VERSION == "0.13.0" and "0.12.0" in REPLAYABLE_ENGINE_VERSIONS


@pytest.mark.parametrize("seed", range(5))
def test_an_inlet_frozen_while_the_supply_moves_is_not_calm(seed):
    window = partial(case(seed=seed).window)
    frozen = window.samples[30].inlet_c
    result = run(changed(window, lambda i, s: {"inlet_c": frozen} if i > 30 else {}))
    report = result.report
    assert report.status == "insufficient_data" and PARTIAL_CLEAR not in codes(report)
    assert codes(report) == ["QUALITY_UNMEASURED_CHANNELS", "QUALITY_INLET_UNCHANGED_S"]
    issue = report.observations[1]
    assert issue.message.startswith(
        "Giriş sıcaklık sensörü 329 s boyunca hiç değişmedi; aynı sürede besleme havası"
    )
    assert issue.message.endswith("Sensör donmuş olabilir.")
    assert metric(result, issue) == {"inlet_unchanged_s": 329.0}


def test_an_inlet_with_one_value_for_the_whole_window_is_not_calm():
    window = partial(case().window, ("inlet_c", "it_load_kw"))
    result = run(changed(window, lambda i, s: {"inlet_c": 22.0}))
    report = result.report
    assert report.status == "insufficient_data" and PARTIAL_CLEAR not in codes(report)
    assert codes(report) == ["QUALITY_UNMEASURED_CHANNELS", "QUALITY_INLET_CONSTANT_S"]
    issue = report.observations[1]
    assert issue.message == (
        "Giriş sıcaklığı 359 s boyunca tek bir değer gösterdi (22 °C); başka bir sıcaklık "
        "kanalıyla doğrulanamadığı için sensörün çalıştığı bilinmiyor. Sensör donmuş olabilir."
    )
    assert metric(result, issue) == {"inlet_constant_s": 359.0}


def test_an_implausibly_cold_inlet_needs_review():
    window = partial(case().window)
    result = run(changed(window, lambda i, s: {"inlet_c": s.inlet_c - 28}))
    report = result.report
    assert report.status == "needs_review" and codes(report)[0] == "MEASURED_LOW_TEMPERATURE"
    observation = report.observations[0]
    assert observation.message.startswith("Giriş sıcaklığı en düşük -5,2 °C oldu (örnek alt sınır 5 °C)")
    assert "COOLING_CAPACITY_LIMIT" not in codes(report) and "MEASURED_LOAD_INCREASE" not in codes(report)
    assert set(metric(result, observation)) == {"inlet_min_c"}


def test_no_difference_between_return_and_supply_air_needs_review():
    window = partial(case().window)
    result = run(changed(window, lambda i, s: {"supply_c": s.return_c}))
    report = result.report
    assert report.status == "needs_review" and codes(report)[0] == "MEASURED_LOW_AIR_DELTA"
    observation = report.observations[0]
    assert observation.message.startswith(
        "Dönüş ile besleme havası arasındaki fark ortalama 0 °C (örnek alt sınır 1 °C)"
    )
    assert metric(result, observation) == {"air_delta_c": 0.0}


@pytest.mark.parametrize("seed", range(5))
def test_a_clean_four_channel_file_is_still_calm_and_names_the_air_difference(seed):
    result = run(partial(case(seed=seed).window))
    report = result.report
    assert codes(report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]
    message = report.observations[0].message
    assert "Dönüş ile besleme havası arasındaki fark ortalama 6" in message
    assert message.endswith("Ölçülmeyen kanallar yüzünden tam teşhis yapılamadı.")
    assert set(metric(result, report.observations[0])) == {
        "inlet_rise_c",
        "inlet_max_c",
        "window_span_s",
        "air_delta_c",
    }


@pytest.mark.parametrize("measured", [FOUR, CHANNELS])
@pytest.mark.parametrize("count", [3, 30, 60])
def test_a_short_window_gets_no_calm_result(measured, count):
    window = case().window
    window = window.model_copy(update={"samples": window.samples[:count]})
    if measured is FOUR:
        window = partial(window)
    result = run(window)
    report = result.report
    assert report.status == "insufficient_data"
    assert "CALM_WINDOW_TOO_SHORT" in codes(report) and PARTIAL_CLEAR not in codes(report)
    observation = next(o for o in report.observations if o.code == "CALM_WINDOW_TOO_SHORT")
    assert observation.message.startswith(
        f'Pencere {count - 1} s ve {count} örnek; "belirti yok" sonucu için en az 60 s ve 30 örnek gerekir.'
    )
    assert metric(result, observation) == {"window_span_s": count - 1, "sample_count": count}


def test_no_short_window_note_where_no_calm_result_is_possible():
    """Without a measured inlet no length gives a calm result; the note would mislead."""
    window = partial(case().window, ("it_load_kw",))
    window = window.model_copy(update={"samples": window.samples[:30]})
    assert codes(run(window).report) == ["QUALITY_UNMEASURED_CHANNELS"]


def test_a_short_window_with_an_anomaly_still_needs_review():
    window = partial(case().window)
    window = window.model_copy(update={"samples": window.samples[:5]})
    report = run(changed(window, lambda i, s: {"inlet_c": 35.0} if i == 4 else {})).report
    assert report.status == "needs_review" and "MEASURED_HIGH_TEMPERATURE" in codes(report)


def test_few_samples_over_a_long_span_get_no_calm_result():
    """Ten rows a minute apart: 9 minutes, but too few samples for a calm result."""
    window = partial(case().window)
    samples = tuple(
        s.model_copy(update={"timestamp": START + timedelta(minutes=i)})
        for i, s in enumerate(window.samples[:10])
    )
    result = Supervisor(Policy(max_gap_s=120)).run(
        AnalysisRequest(window=window.model_copy(update={"samples": samples}), as_of=samples[-1].timestamp)
    )
    assert "CALM_WINDOW_TOO_SHORT" in codes(result.report) and PARTIAL_CLEAR not in codes(result.report)


def test_sixty_one_samples_are_long_enough():
    window = case().window
    window = window.model_copy(update={"samples": window.samples[:61]})
    assert run(window).report.status == "clear"
    assert codes(run(partial(window)).report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]


def test_complete_windows_are_untouched():
    window = case().window
    on, off = run(window), run(window, replay_policy(Policy(), "0.11.0"))
    # Only the new sample-count evidence differs; the verdict, text and checks do not.
    assert on.report.model_dump(exclude={"evidence_ids"}) == off.report.model_dump(exclude={"evidence_ids"})
    assert on.report.status == "clear"
    assert {e.metric for e in on.evidence} - {e.metric for e in off.evidence} == {"sample_count"}


def test_the_rules_are_outside_incident_identity_and_off_for_older_engines():
    assert set(NEW_RULES) <= IDENTITY_EXCLUDED
    request = AnalysisRequest(window=partial(case().window), as_of=START)
    assert incident_identifier(request, Policy()) == incident_identifier(
        request, replay_policy(Policy(), "0.11.0")
    )
    for older in ("0.11.0", "0.10.0", "0.9.0", "0.8.0", "0.7.0", "0.6.1"):
        policy = replay_policy(Policy(), older)
        assert policy.inlet_without_reference is False
        assert (policy.low_inlet_c, policy.min_air_delta_c) == (None, None)
        assert (policy.min_clear_span_s, policy.min_clear_samples) == (None, None)
    current = replay_policy(Policy(), "0.12.0")
    assert current.inlet_without_reference is True and current.low_inlet_c == 5.0
    assert (current.min_air_delta_c, current.min_clear_span_s, current.min_clear_samples) == (1.0, 60.0, 30)


def test_engine_0110_records_replay_exactly_and_a_fresh_run_reopens_the_incident(tmp_path):
    """A real record written by engine 0.11.0: a four-channel normal window whose inlet
    repeats sample 30's value. Engine 0.11.0 called it calm and the incident closed."""
    original = RecordedAnalysis.model_validate_json(
        (FIXTURES / "engine_0110_partial_frozen_record.json").read_text()
    )
    assert original.engine_version == "0.11.0"
    assert codes(original.result.report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        incident_id = original.result.incident_id
        assert repo.get_incident(incident_id).auto_closed
        service = HistoryService(repo)
        replay = service.replay(original.run_id)
        assert replay.matches and replay.differences == ()
        assert replay.record.policy.inlet_without_reference is False
        assert repo.get_incident(incident_id).status == IncidentStatus.CLOSED
        fresh = service.analyze(original.request, policy=original.policy, actor="engine-0.12.0")
        assert codes(fresh.result.report) == ["QUALITY_UNMEASURED_CHANNELS", "QUALITY_INLET_UNCHANGED_S"]
        assert fresh.result.incident_id == incident_id
        incident = repo.get_incident(incident_id)
        assert incident.status == IncidentStatus.OPEN and not incident.auto_closed
        assert repo.audit(incident_id)[0].reason == AUTO_REOPENED_REASON
