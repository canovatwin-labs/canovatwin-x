"""Engine 0.10.0: a source that does not measure every channel still reports what its own
channels show (inlet rise, high inlet, load near capacity) as an anomaly with no cause,
with checks that fit. Complete windows analyse as before; engine 0.9.0 records replay
exactly."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from canovatwin.analysis.checks import (
    CAPACITY_CHECK,
    CONFIRM_TEMPERATURE_CHECK,
    UNMEASURED_CHANNELS_CHECK,
    UNMEASURED_SIDE_CHECK,
)
from canovatwin.analysis.quality import check_quality
from canovatwin.contracts import AnalysisRequest, TelemetryWindow
from canovatwin.coverage import CHANNELS
from canovatwin.history import HistoryService
from canovatwin.identity import incident_identifier
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.models import RecordedAnalysis
from canovatwin.persistence.sqlite import SQLiteRepository
from canovatwin.policy import IDENTITY_EXCLUDED, Policy, replay_policy
from canovatwin.state import AnalysisContext
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario

START = datetime(2026, 1, 1, tzinfo=UTC)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FOUR = ("inlet_c", "return_c", "supply_c", "it_load_kw")
HARSH = OperatingConditions(workload="batch", baseline_load_kw=7.5, ambient_c=39, fan_response_s=18)


def case(scenario, seed=0, conditions=None, count=360):
    return generate_operating_case(
        GenerationMetadata(
            scenario=scenario,
            count=count,
            seed=seed,
            start=START,
            conditions=conditions or OperatingConditions(),
        )
    )


def partial(window, measured=FOUR):
    """The window as a site export with only ``measured`` channels, declared as such."""
    unmeasured = tuple(name for name in CHANNELS if name not in measured)
    samples = tuple(s.model_copy(update=dict.fromkeys(unmeasured)) for s in window.samples)
    return TelemetryWindow(
        source="declared_external", asset_id=window.asset_id, samples=samples, unmeasured=unmeasured
    )


def run(window, policy=None):
    request = AnalysisRequest(window=window, as_of=window.samples[-1].timestamp)
    return Supervisor(policy).run(request)


def codes(report):
    return [o.code for o in report.observations]


def test_partial_cooling_loss_reports_the_rise_without_a_cause():
    result = run(partial(case(Scenario.COOLING_LOSS).window))
    report = result.report
    assert result.status == "completed" and report.status == "needs_review"
    assert codes(report) == ["MEASURED_TEMPERATURE_RISE", "QUALITY_UNMEASURED_CHANNELS"]
    rise = report.observations[0].message
    assert rise.startswith("Giriş sıcaklığı 6 dakikalık pencerede ortalama ")
    assert rise.endswith("Ölçülmeyen kanallar yüzünden neden belirlenemedi.")
    assert report.hypotheses == ()
    assert "neden belirlenemedi" in report.summary
    assert "Yalnız ölçülen kanallara bakıldı; neden adayı üretilmedi." in " ".join(report.limitations)
    assert "Mevcut kurallar" not in " ".join(report.limitations)
    assert report.next_checks == (CONFIRM_TEMPERATURE_CHECK, UNMEASURED_SIDE_CHECK, UNMEASURED_CHANNELS_CHECK)
    evidence = {e.metric: e for e in result.evidence if e.producer == "A02"}
    assert evidence["inlet_rise_c"].value >= Policy().temperature_rise_c
    assert {"inlet_max_c", "load_increase_kw", "cooling_capacity_use"} <= set(evidence)


def test_partial_normal_window_stays_insufficient_with_a_completion_check():
    """Engine 0.10.0's rules; engine 0.11.0 adds PARTIAL_CLEAR (test_engine_0110_rules)."""
    report = run(partial(case(Scenario.NORMAL).window), Policy(partial_clear=False)).report
    assert report.status == "insufficient_data"
    assert codes(report) == ["QUALITY_UNMEASURED_CHANNELS"]
    assert report.next_checks == (UNMEASURED_CHANNELS_CHECK,)


@pytest.mark.parametrize("seed", [0, 7, 13])
def test_partial_hard_normal_agrees_with_the_complete_window_and_names_capacity(seed):
    full = case(Scenario.NORMAL, seed, HARSH)
    complete = run(full.window).report
    report = run(partial(full.window)).report
    assert report.status == complete.status == "needs_review"
    assert "COOLING_CAPACITY_LIMIT" in codes(report) and "COOLING_CAPACITY_LIMIT" in codes(complete)
    capacity = next(o for o in report.observations if o.code == "COOLING_CAPACITY_LIMIT")
    assert (
        capacity.message
        == next(o for o in complete.observations if o.code == "COOLING_CAPACITY_LIMIT").message
    )
    assert CAPACITY_CHECK in report.next_checks


def test_load_surge_says_the_load_rose_too():
    report = run(partial(case(Scenario.LOAD_SURGE).window)).report
    assert "MEASURED_LOAD_INCREASE" in codes(report)


def test_complete_windows_are_untouched():
    window = case(Scenario.COOLING_LOSS).window
    on, off = run(window), run(window, Policy(measured_only_anomaly=False))
    assert on.report == off.report and on.evidence == off.evidence


@pytest.mark.parametrize(
    "measured",
    [
        # Inlet not measured: nothing to read a trend from (LBNL "strict" mapping).
        ("return_c", "supply_c", "it_load_kw"),
    ],
)
def test_no_trend_without_a_measured_inlet(measured):
    report = run(partial(case(Scenario.COOLING_LOSS).window, measured)).report
    assert report.status == "insufficient_data" and not any(c.startswith("MEASURED_") for c in codes(report))


def test_other_quality_issues_are_reported_not_read_as_a_trend():
    window = partial(case(Scenario.COOLING_LOSS).window)
    samples = list(window.samples)
    samples[100] = samples[100].model_copy(update={"return_c": None})  # a gap in a measured channel
    window = window.model_copy(update={"samples": tuple(samples)})
    report = run(window).report
    assert report.status == "insufficient_data"
    assert "QUALITY_MISSING_VALUES" in codes(report)
    assert not any(c.startswith("MEASURED_") for c in codes(report))


def test_long_windows_are_described_in_hours():
    window = partial(case(Scenario.COOLING_LOSS).window)
    stretched = tuple(
        s.model_copy(update={"timestamp": START.replace(hour=0) + (s.timestamp - START) * 30})
        for s in window.samples
    )
    window = window.model_copy(update={"samples": stretched})
    request = AnalysisRequest(window=window, as_of=stretched[-1].timestamp)
    policy = Policy(max_gap_s=60, max_window_s=36_000)
    quality = check_quality(AnalysisContext("INC-test", request, policy))
    assert quality.measured_anomalies[0].message.startswith("Giriş sıcaklığı 3 saatlik pencerede")


def test_the_rule_is_outside_incident_identity_and_off_for_older_engines():
    assert "measured_only_anomaly" in IDENTITY_EXCLUDED
    request = AnalysisRequest(window=partial(case(Scenario.NORMAL).window), as_of=START)
    assert incident_identifier(request, Policy()) == incident_identifier(
        request, Policy(measured_only_anomaly=False)
    )
    for older in ("0.9.0", "0.8.0", "0.7.0", "0.6.1"):
        assert replay_policy(Policy(), older).measured_only_anomaly is False
    assert replay_policy(Policy(), "0.10.0").measured_only_anomaly is True


def test_engine_090_records_replay_exactly(tmp_path):
    """A real record written by engine 0.9.0: a 4-channel cooling-loss CSV upload."""
    original = RecordedAnalysis.model_validate_json((FIXTURES / "engine_090_partial_record.json").read_text())
    assert original.engine_version == "0.9.0"
    assert original.result.report.status == "insufficient_data"
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        service = HistoryService(repo)
        replay = service.replay(original.run_id)
        assert replay.matches and replay.differences == ()
        assert replay.record.policy.measured_only_anomaly is False
        # The same incident analysed by engine 0.10.0 now says the inlet rose.
        fresh = service.analyze(original.request, policy=Policy.model_validate(original.policy.model_dump()))
        assert fresh.result.report.status == "needs_review"
        assert "MEASURED_TEMPERATURE_RISE" in codes(fresh.result.report)
        assert fresh.result.incident_id == original.result.incident_id
