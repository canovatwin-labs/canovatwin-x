"""Buyer round 3, A1: only results that need a look join the review queue.

A clear result is recorded as an incident that is closed on creation, with that written in
its audit trail. A person can reopen it; technician feedback counts it apart.
"""

import pytest

from canovatwin.history import HistoryService
from canovatwin.persistence.models import IncidentStatus, Transition, needs_attention
from canovatwin.persistence.sqlite import AUTO_CLOSED_REASON, SQLiteRepository
from canovatwin.policy import Policy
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
