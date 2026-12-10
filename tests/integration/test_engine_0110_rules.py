"""Engine 0.11.0 (buyer round 3, A2): a partial source whose measured channels show nothing
gets its own calm result instead of a bare "insufficient data". The status stays
"insufficient_data" (no full diagnosis was possible); the report carries PARTIAL_CLEAR, a
plain summary and a limitation, and its incident is created closed. Engine 0.10.0 records
replay exactly."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from canovatwin.analysis.checks import UNMEASURED_CHANNELS_CHECK
from canovatwin.contracts import PARTIAL_CLEAR, AnalysisRequest, TelemetryWindow
from canovatwin.coverage import CHANNELS
from canovatwin.history import HistoryService
from canovatwin.identity import incident_identifier
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.models import IncidentStatus, RecordedAnalysis
from canovatwin.persistence.sqlite import SQLiteRepository
from canovatwin.policy import IDENTITY_EXCLUDED, REPLAYABLE_ENGINE_VERSIONS, Policy, replay_policy
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario
from canovatwin.version import ENGINE_VERSION

START = datetime(2026, 1, 1, tzinfo=UTC)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FOUR = ("inlet_c", "return_c", "supply_c", "it_load_kw")


def case(scenario, seed=0, conditions=None):
    return generate_operating_case(
        GenerationMetadata(
            scenario=scenario,
            count=360,
            seed=seed,
            start=START,
            conditions=conditions or OperatingConditions(),
        )
    )


def partial(window, measured=FOUR):
    unmeasured = tuple(name for name in CHANNELS if name not in measured)
    samples = tuple(s.model_copy(update=dict.fromkeys(unmeasured)) for s in window.samples)
    return TelemetryWindow(
        source="declared_external", asset_id=window.asset_id, samples=samples, unmeasured=unmeasured
    )


def run(window, policy=None):
    return Supervisor(policy).run(AnalysisRequest(window=window, as_of=window.samples[-1].timestamp))


def codes(report):
    return [o.code for o in report.observations]


def test_engine_version():
    # Engine 0.12.0 adds what a calm result needs (test_engine_0120_rules); 0.11.0 replays.
    assert ENGINE_VERSION == "0.13.0" and "0.11.0" in REPLAYABLE_ENGINE_VERSIONS


@pytest.mark.parametrize("seed", range(5))
def test_a_clean_four_channel_file_says_nothing_was_found_on_the_measured_channels(seed):
    """Engine 0.11.0's rules; engine 0.12.0 adds the air difference to the message."""
    result = run(partial(case(Scenario.NORMAL, seed).window), replay_policy(Policy(), "0.11.0"))
    report = result.report
    assert result.status == "completed" and report.status == "insufficient_data"
    assert codes(report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]
    assert report.summary.startswith("Ölçülen kanallarda belirti yok (kısmi kapsam)")
    message = report.observations[0].message
    assert message.startswith(
        "Ölçülen kanallarda belirti yok: giriş sıcaklığı 6 dakikalık pencerede ortalama "
    )
    assert "(eşikler 1 °C artış ve 27 °C)" in message
    assert message.endswith("Ölçülmeyen kanallar yüzünden tam teşhis yapılamadı.")
    limitations = " ".join(report.limitations)
    assert "belirti olmaması ölçülmeyen taraftaki bir arızayı dışlamaz" in limitations
    assert report.hypotheses == () and report.next_checks == (UNMEASURED_CHANNELS_CHECK,)
    # Every number it quotes is evidence the verifier already checked.
    evidence = {e.evidence_id: e.metric for e in result.evidence}
    assert {evidence[i] for i in report.observations[0].evidence_ids} == {
        "inlet_rise_c",
        "inlet_max_c",
        "window_span_s",
    }


@pytest.mark.parametrize(
    "scenario", [Scenario.COOLING_LOSS, Scenario.AIRFLOW_RESTRICTION, Scenario.LOAD_SURGE]
)
def test_measured_anomalies_still_need_review(scenario):
    report = run(partial(case(scenario).window)).report
    assert report.status == "needs_review" and PARTIAL_CLEAR not in codes(report)


def test_no_calm_result_without_a_measured_inlet_or_with_other_quality_issues():
    window = partial(case(Scenario.NORMAL).window, ("return_c", "supply_c", "it_load_kw"))
    assert codes(run(window).report) == ["QUALITY_UNMEASURED_CHANNELS"]
    window = partial(case(Scenario.NORMAL).window)
    samples = list(window.samples)
    samples[100] = samples[100].model_copy(update={"return_c": None})
    report = run(window.model_copy(update={"samples": tuple(samples)})).report
    assert report.status == "insufficient_data" and PARTIAL_CLEAR not in codes(report)
    assert "QUALITY_MISSING_VALUES" in codes(report)


def test_complete_windows_and_the_older_rule_are_untouched():
    window = case(Scenario.NORMAL).window
    on, off = run(window), run(window, Policy(partial_clear=False))
    assert on.report == off.report and on.report.status == "clear"
    window = partial(case(Scenario.NORMAL).window)
    old = run(window, Policy(partial_clear=False)).report
    assert codes(old) == ["QUALITY_UNMEASURED_CHANNELS"]
    assert (
        run(window, Policy(measured_only_anomaly=False)).report
        == run(window, Policy(measured_only_anomaly=False, partial_clear=False)).report
    )


def test_the_rule_is_outside_incident_identity_and_off_for_older_engines():
    assert "partial_clear" in IDENTITY_EXCLUDED
    request = AnalysisRequest(window=partial(case(Scenario.NORMAL).window), as_of=START)
    assert incident_identifier(request, Policy()) == incident_identifier(request, Policy(partial_clear=False))
    for older in ("0.10.0", "0.9.0", "0.8.0", "0.7.0", "0.6.1"):
        assert replay_policy(Policy(), older).partial_clear is False
    assert replay_policy(Policy(), "0.11.0").partial_clear is True


def test_engine_0100_records_replay_exactly_and_a_fresh_run_is_calm(tmp_path):
    """A real record written by engine 0.10.0: a 4-channel normal window as a site export."""
    original = RecordedAnalysis.model_validate_json(
        (FIXTURES / "engine_0100_partial_normal_record.json").read_text()
    )
    assert original.engine_version == "0.10.0"
    assert codes(original.result.report) == ["QUALITY_UNMEASURED_CHANNELS"]
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        # Saved by the current application, the old record still joins the queue: its
        # report has no PARTIAL_CLEAR.
        assert repo.get_incident(original.result.incident_id).status == IncidentStatus.OPEN
        service = HistoryService(repo)
        replay = service.replay(original.run_id)
        assert replay.matches and replay.differences == ()
        assert replay.record.policy.partial_clear is False
        # The same window analysed by engine 0.11.0 is the calm result. It joins the
        # existing incident, whose status a later run leaves alone.
        assert original.policy.partial_clear is True  # the field's default when read today
        fresh = service.analyze(original.request, policy=original.policy, actor="engine-0.11.0")
        assert codes(fresh.result.report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]
        assert fresh.result.incident_id == original.result.incident_id
