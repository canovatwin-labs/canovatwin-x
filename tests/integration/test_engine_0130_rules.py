"""Engine 0.13.0 (system audit, 10 December 2026, finding 11): a calm result needs a window
the rules were made for.

The rise rule compares the first and last third of the window. In a site file of one row
an hour, 600 rows span 25 days; a day of warmer inlet then moves a third's mean by little
and the window was called calm. Neither "clear" nor the partial calm result is given for
a window longer than 12 hours (CALM_WINDOW_TOO_LONG); anomalies are still reported.

Engine 0.12.0 records replay exactly.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from canovatwin.analysis.checks import SHORTER_WINDOW_CHECK
from canovatwin.analysis.reporting import LONG_WINDOW_SUMMARY
from canovatwin.contracts import PARTIAL_CLEAR, AnalysisRequest, TelemetryWindow
from canovatwin.coverage import CHANNELS
from canovatwin.dataset_intake.upload import intake_limits
from canovatwin.history import HistoryService
from canovatwin.identity import incident_identifier
from canovatwin.persistence.models import IncidentStatus, RecordedAnalysis
from canovatwin.persistence.sqlite import AUTO_REOPENED_REASON, SQLiteRepository
from canovatwin.policy import (
    IDENTITY_EXCLUDED,
    REPLAYABLE_ENGINE_VERSIONS,
    Policy,
    default_policy,
    replay_policy,
)
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario, generate_case
from canovatwin.version import ENGINE_VERSION

START = datetime(2026, 1, 1, tzinfo=UTC)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FOUR = ("inlet_c", "return_c", "supply_c", "it_load_kw")


def site_window(step_s: float, count=600, seed=3, measured=FOUR, update=None) -> TelemetryWindow:
    """A normal twin window read as a site file with one row every ``step_s`` seconds."""
    unmeasured = tuple(name for name in CHANNELS if name not in measured)
    source = generate_case(Scenario.NORMAL, count=count, seed=seed, start=START).window.samples
    samples = tuple(
        s.model_copy(
            update=dict.fromkeys(unmeasured)
            | {"timestamp": START + timedelta(seconds=step_s * i)}
            | (update(i, s) if update else {})
        )
        for i, s in enumerate(source)
    )
    return TelemetryWindow(
        source="declared_external", asset_id="site-upload-01", samples=samples, unmeasured=unmeasured
    )


def run(window, interval_s, older=None):
    """As the CSV route analyses an upload: gap and window limits follow the interval."""
    request = AnalysisRequest(window=window, as_of=window.samples[-1].timestamp)
    policy = Policy.model_validate(default_policy(request).model_dump() | intake_limits(interval_s, window))
    return Supervisor(replay_policy(policy, older) if older else policy).run(request)


def codes(report):
    return [o.code for o in report.observations]


def test_engine_version():
    assert ENGINE_VERSION == "0.13.0" and "0.12.0" in REPLAYABLE_ENGINE_VERSIONS


def test_a_day_of_warmer_inlet_in_a_25_day_hourly_file_is_no_longer_calm():
    window = site_window(3600, update=lambda i, s: {"inlet_c": s.inlet_c + 3.0} if i >= 576 else {})
    assert codes(run(window, 3600, older="0.12.0").report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]
    report = run(window, 3600).report
    assert report.status == "insufficient_data"
    assert codes(report) == ["CALM_WINDOW_TOO_LONG", "QUALITY_UNMEASURED_CHANNELS"]
    assert report.observations[0].message.startswith("Pencere 599 saat (25 gün);")
    assert "en fazla 12 saatlik pencereye" in report.observations[0].message
    assert report.summary == LONG_WINDOW_SUMMARY and SHORTER_WINDOW_CHECK in report.next_checks


def test_a_long_complete_window_is_not_clear_either():
    window = site_window(3600, measured=CHANNELS)
    assert run(window, 3600, older="0.12.0").report.status == "clear"
    report = run(window, 3600).report
    assert report.status == "insufficient_data" and codes(report) == ["CALM_WINDOW_TOO_LONG"]


def test_a_working_day_of_minute_rows_keeps_its_calm_result():
    """The public building days are 600 minute rows (08:00–17:59), just under 10 hours."""
    report = run(site_window(60), 60).report
    assert codes(report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]


def test_twelve_hours_is_the_limit():
    exactly = site_window(1440, count=31)  # 30 steps of 24 minutes
    assert codes(run(exactly, 1440).report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]
    longer = site_window(1441, count=31)
    assert codes(run(longer, 1441).report) == ["CALM_WINDOW_TOO_LONG", "QUALITY_UNMEASURED_CHANNELS"]


def test_an_anomaly_in_a_long_window_still_needs_review():
    window = site_window(3600, update=lambda i, s: {"inlet_c": 35.0} if i == 300 else {})
    report = run(window, 3600).report
    assert report.status == "needs_review" and "MEASURED_HIGH_TEMPERATURE" in codes(report)
    assert "CALM_WINDOW_TOO_LONG" not in codes(report)


def test_the_rule_is_outside_incident_identity_and_off_for_older_engines():
    assert "max_clear_span_s" in IDENTITY_EXCLUDED
    assert Policy().max_clear_span_s == 12 * 3600
    request = AnalysisRequest(window=site_window(3600), as_of=START)
    assert incident_identifier(request, Policy()) == incident_identifier(
        request, replay_policy(Policy(), "0.12.0")
    )
    for older in ("0.12.0", "0.11.0", "0.10.0", "0.9.0", "0.8.0", "0.7.0", "0.6.1"):
        assert replay_policy(Policy(), older).max_clear_span_s is None
    assert replay_policy(Policy(), "0.13.0").max_clear_span_s == 12 * 3600


def test_engine_0120_records_replay_exactly_and_a_fresh_run_reopens_the_incident(tmp_path):
    """A real record written by engine 0.12.0: 30 hourly rows of a four-channel normal
    window (29 hours). Engine 0.12.0 called it calm and the incident closed."""
    original = RecordedAnalysis.model_validate_json(
        (FIXTURES / "engine_0120_hourly_calm_record.json").read_text()
    )
    assert original.engine_version == "0.12.0"
    assert codes(original.result.report) == [PARTIAL_CLEAR, "QUALITY_UNMEASURED_CHANNELS"]
    with SQLiteRepository(tmp_path / "history.sqlite3", create=True) as repo:
        repo.save(original)
        incident_id = original.result.incident_id
        assert repo.get_incident(incident_id).auto_closed
        service = HistoryService(repo)
        replay = service.replay(original.run_id)
        assert replay.matches and replay.differences == ()
        assert replay.record.policy.max_clear_span_s is None
        assert repo.get_incident(incident_id).status == IncidentStatus.CLOSED
        fresh = service.analyze(original.request, policy=original.policy, actor="engine-0.13.0")
        assert codes(fresh.result.report) == ["CALM_WINDOW_TOO_LONG", "QUALITY_UNMEASURED_CHANNELS"]
        assert fresh.result.incident_id == incident_id
        incident = repo.get_incident(incident_id)
        assert incident.status == IncidentStatus.OPEN and not incident.auto_closed
        assert repo.audit(incident_id)[0].reason == AUTO_REOPENED_REASON
