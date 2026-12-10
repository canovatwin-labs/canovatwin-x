"""Buyer round 3, A1: only results that need a look join the review queue.

A clear result is recorded as an incident that is closed on creation, with that written in
its audit trail. A person can reopen it; technician feedback counts it apart.
"""

from datetime import UTC, datetime

import pytest

from canovatwin.contracts import AnalysisRequest
from canovatwin.history import HistoryService
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.models import IncidentStatus, Transition, needs_attention
from canovatwin.persistence.sqlite import AUTO_CLOSED_REASON, AUTO_REOPENED_REASON, SQLiteRepository
from canovatwin.policy import Policy, default_policy
from canovatwin.telemetry import Scenario


@pytest.fixture
def repo(tmp_path):
    with SQLiteRepository(tmp_path / "queue.sqlite3", create=True) as repository:
        yield repository


def test_a_clear_result_is_created_closed_and_says_why(repo, request_factory):
    record = HistoryService(repo).analyze(request_factory())
    assert record.result.report.status == "clear"
    incident = repo.get_incident(record.result.incident_id)
    assert incident.status == IncidentStatus.CLOSED and incident.auto_closed
    created = repo.audit(incident.incident_id)[-1]
    assert created.action == "incident_created"
    assert created.old_status is None and created.new_status == IncidentStatus.CLOSED
    assert created.reason == AUTO_CLOSED_REASON and created.outcome is None


@pytest.mark.parametrize(
    ("scenario", "policy", "expected"),
    [
        (Scenario.FAN_LOSS, None, "needs_review"),
        (Scenario.SENSOR_MISSING, None, "insufficient_data"),
        (Scenario.NORMAL, Policy(max_agents=1), None),
    ],
)
def test_review_blocked_and_unusable_results_join_the_queue(
    repo, request_factory, scenario, policy, expected
):
    record = HistoryService(repo).analyze(request_factory(scenario), policy=policy)
    report = record.result.report
    assert (report.status if report else None) == expected
    assert needs_attention(record.result)
    incident = repo.get_incident(record.result.incident_id)
    assert incident.status == IncidentStatus.OPEN and not incident.auto_closed
    assert repo.audit(incident.incident_id)[-1].reason == "Analysis window recorded"


def test_the_queue_filter_leaves_out_closed_incidents(repo, request_factory):
    history = HistoryService(repo)
    clear = history.analyze(request_factory())
    fault = history.analyze(request_factory(Scenario.COOLING_LOSS))
    assert {i.incident_id for i in repo.list_incidents()} == {
        clear.result.incident_id,
        fault.result.incident_id,
    }
    assert [i.incident_id for i in repo.list_incidents(pending=True)] == [fault.result.incident_id]
    rollup = repo.asset_inventory(("synthetic-unit-01",))[0]
    assert rollup.incident_count == 2 and rollup.open_incident_count == 1
    with pytest.raises(ValueError):
        repo.list_incidents(pending="yes")


def test_auto_closed_incidents_are_counted_apart_from_technician_feedback(repo, request_factory):
    record = HistoryService(repo).analyze(request_factory())
    incident_id = record.result.incident_id
    summary = repo.feedback_summary()
    assert (summary.closed, summary.auto_closed, summary.without_feedback) == (0, 1, 0)
    # A person reopens it, reviews and closes it: it is now theirs, with their outcome.
    for revision, target in (
        (1, IncidentStatus.OPEN),
        (2, IncidentStatus.INVESTIGATING),
        (3, IncidentStatus.CLOSED),
    ):
        repo.transition(
            Transition(
                incident_id=incident_id,
                target=target,
                expected_revision=revision,
                actor="technician",
                reason="Sahada bakıldı",
                outcome="false_alarm" if target == IncidentStatus.CLOSED else None,
            )
        )
        incident = repo.get_incident(incident_id)
        assert not incident.auto_closed
    summary = repo.feedback_summary()
    assert (summary.closed, summary.auto_closed, summary.false_alarm) == (1, 0, 1)


def test_a_replay_leaves_an_auto_closed_incident_closed(repo, request_factory):
    history = HistoryService(repo)
    original = history.analyze(request_factory())
    replay = history.replay(original.run_id)
    assert replay.matches
    incident = repo.get_incident(original.result.incident_id)
    assert incident.status == IncidentStatus.CLOSED and incident.auto_closed
    assert incident.run_count == 2 and incident.revision == 2


def test_the_summary_carries_the_latest_observation_codes(repo, request_factory):
    record = HistoryService(repo).analyze(request_factory(Scenario.SENSOR_MISSING))
    incident = repo.get_incident(record.result.incident_id)
    assert incident.latest_observation_codes == tuple(o.code for o in record.result.report.observations)
    assert incident.latest_observation_codes
    blocked = HistoryService(repo).analyze(request_factory(Scenario.FAN_LOSS), policy=Policy(max_agents=1))
    assert repo.get_incident(blocked.result.incident_id).latest_observation_codes == ()


# Application 0.25.2 (system audit, finding 1): the same window analysed again can find
# what the first run did not, because some settings are left out of the incident identity.
def frozen_inlet_request(seed=0):
    """Batch load, inlet sensor frozen after sample 30: clear at 1 °C declared resolution,
    a frozen sensor ("Veri yetersiz") without it."""
    case = generate_operating_case(
        GenerationMetadata(
            scenario=Scenario.NORMAL,
            count=360,
            seed=seed,
            start=datetime(2026, 11, 1, 8, tzinfo=UTC),
            conditions=OperatingConditions(workload="batch", baseline_load_kw=6.0),
        )
    )
    value = case.window.samples[30].inlet_c
    samples = tuple(
        s.model_copy(update={"inlet_c": value}) if i > 30 else s for i, s in enumerate(case.window.samples)
    )
    return AnalysisRequest(
        window=case.window.model_copy(update={"samples": samples}), as_of=case.observation_time
    )


def coarse_and_plain(request):
    base = default_policy(request).model_dump()
    return Policy.model_validate(base | {"temperature_resolution_c": 1.0}), Policy.model_validate(base)


def test_a_later_finding_reopens_an_auto_closed_incident(repo):
    request = frozen_inlet_request()
    coarse, plain = coarse_and_plain(request)
    history = HistoryService(repo)
    first = history.analyze(request, policy=coarse)
    assert first.result.report.status == "clear"
    assert repo.get_incident(first.result.incident_id).auto_closed
    second = history.analyze(request, policy=plain, actor="technician")
    assert second.result.incident_id == first.result.incident_id
    assert second.result.report.status == "insufficient_data" and needs_attention(second.result)
    incident = repo.get_incident(second.result.incident_id)
    assert incident.status == IncidentStatus.OPEN and not incident.auto_closed
    assert incident.revision == 3 and incident.run_count == 2
    assert [i.incident_id for i in repo.list_incidents(pending=True)] == [incident.incident_id]
    reopened = repo.audit(incident.incident_id)[0]
    assert reopened.action == "status_changed" and reopened.run_id == second.run_id
    assert (reopened.old_status, reopened.new_status) == (IncidentStatus.CLOSED, IncidentStatus.OPEN)
    assert reopened.reason == AUTO_REOPENED_REASON and reopened.actor == "technician"
    assert reopened.revision == 3 and reopened.outcome is None
    summary = repo.feedback_summary()
    assert (summary.closed, summary.auto_closed) == (0, 0)


def test_the_thesis_count_twenty_of_twenty_seeds_reopen(tmp_path):
    """THESIS_CONCLUSION.md section 3: in 20 of 20 seeds the first run is clear and the
    second finds the frozen sensor on the same incident; all 20 now reopen and queue."""
    reopened = 0
    for seed in range(20):
        request = frozen_inlet_request(seed)
        coarse, plain = coarse_and_plain(request)
        with SQLiteRepository(tmp_path / f"seed-{seed}.sqlite3", create=True) as repository:
            history = HistoryService(repository)
            first = history.analyze(request, policy=coarse)
            second = history.analyze(request, policy=plain)
            assert first.result.report.status == "clear", seed
            assert second.result.report.status == "insufficient_data", seed
            assert second.result.incident_id == first.result.incident_id, seed
            queue = [i.incident_id for i in repository.list_incidents(pending=True)]
            reopened += queue == [second.result.incident_id]
    assert reopened == 20


def test_a_later_clear_result_leaves_an_auto_closed_incident_closed(repo):
    request = frozen_inlet_request()
    coarse, _ = coarse_and_plain(request)
    history = HistoryService(repo)
    first = history.analyze(request, policy=coarse)
    history.analyze(request, policy=coarse)
    incident = repo.get_incident(first.result.incident_id)
    assert incident.status == IncidentStatus.CLOSED and incident.auto_closed and incident.revision == 2


def test_a_person_closed_incident_stays_closed_on_a_later_finding(repo):
    request = frozen_inlet_request()
    coarse, plain = coarse_and_plain(request)
    history = HistoryService(repo)
    incident_id = history.analyze(request, policy=coarse).result.incident_id
    for revision, target in (
        (1, IncidentStatus.OPEN),
        (2, IncidentStatus.INVESTIGATING),
        (3, IncidentStatus.CLOSED),
    ):
        repo.transition(
            Transition(
                incident_id=incident_id,
                target=target,
                expected_revision=revision,
                actor="technician",
                reason="Sahada bakıldı",
                outcome="false_alarm" if target == IncidentStatus.CLOSED else None,
            )
        )
    history.analyze(request, policy=plain)
    incident = repo.get_incident(incident_id)
    # A person's closing is their decision; the new run is recorded, the status kept.
    assert incident.status == IncidentStatus.CLOSED and not incident.auto_closed
    assert incident.revision == 5 and repo.audit(incident_id)[0].action == "analysis_saved"


def test_a_replay_never_reopens(repo):
    request = frozen_inlet_request()
    coarse, plain = coarse_and_plain(request)
    history = HistoryService(repo)
    history.analyze(request, policy=coarse)
    finding = history.analyze(request, policy=plain)
    incident_id = finding.result.incident_id
    for revision, target in ((3, IncidentStatus.INVESTIGATING), (4, IncidentStatus.CLOSED)):
        repo.transition(
            Transition(
                incident_id=incident_id,
                target=target,
                expected_revision=revision,
                actor="technician",
                reason="Sensör değiştirildi",
                outcome="confirmed" if target == IncidentStatus.CLOSED else None,
            )
        )
    replay = history.replay(finding.run_id)
    assert replay.matches and needs_attention(replay.record.result)
    incident = repo.get_incident(incident_id)
    assert incident.status == IncidentStatus.CLOSED and incident.revision == 6
