"""Technician feedback: chosen when an incident is closed, kept in the audit trail, counted
on one page, and never allowed to change an analysis result."""

import sqlite3
from contextlib import closing

import pytest

from canovatwin.persistence.models import IncidentStatus, Transition
from canovatwin.persistence.schema import SCHEMA_VERSION
from canovatwin.persistence.sqlite import SQLiteRepository
from canovatwin.telemetry import Scenario


def analysed(api, writer, seed):
    response = api.post(
        "/api/v1/analyses/scenario",
        headers=writer,
        json={"scenario": "fan_loss", "count": 120, "seed": seed, "profile": "core6"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def close(api, writer, incident_id, outcome, revision=1):
    base = f"/api/v1/incidents/{incident_id}/status"
    step = api.post(
        base,
        headers=writer,
        json={"target": "investigating", "expected_revision": revision, "reason": "İnceleniyor"},
    )
    assert step.status_code == 200, step.text
    return api.post(
        base,
        headers=writer,
        json={
            "target": "closed",
            "expected_revision": revision + 1,
            "reason": "Sahada kontrol edildi",
            "outcome": outcome,
        },
    )


def test_closing_requires_an_outcome_and_only_closing_takes_one(api, writer):
    record = analysed(api, writer, 1)
    base = f"/api/v1/incidents/{record['result']['incident_id']}/status"
    assert (
        api.post(
            base,
            headers=writer,
            json={"target": "investigating", "expected_revision": 1, "reason": "x", "outcome": "confirmed"},
        ).status_code
        == 422
    )
    api.post(base, headers=writer, json={"target": "investigating", "expected_revision": 1, "reason": "x"})
    missing = api.post(base, headers=writer, json={"target": "closed", "expected_revision": 2, "reason": "x"})
    assert missing.status_code == 422
    wrong = api.post(
        base,
        headers=writer,
        json={"target": "closed", "expected_revision": 2, "reason": "x", "outcome": "maybe"},
    )
    assert wrong.status_code == 422


def test_outcome_is_in_the_audit_trail_and_counted(api, writer, reader):
    outcomes = ["confirmed", "false_alarm", "other_cause", "unknown", "false_alarm"]
    for seed, outcome in enumerate(outcomes):
        record = analysed(api, writer, seed)
        incident_id = record["result"]["incident_id"]
        assert close(api, writer, incident_id, outcome).status_code == 200
        audit = api.get(f"/api/v1/incidents/{incident_id}/audit", headers=reader).json()["items"]
        assert audit[0]["new_status"] == "closed" and audit[0]["outcome"] == outcome
        assert all(event["outcome"] is None for event in audit[1:])
    summary = api.get("/api/v1/feedback", headers=reader).json()
    assert summary == {
        "closed": 5,
        "confirmed": 1,
        "false_alarm": 2,
        "other_cause": 1,
        "unknown": 1,
        "without_feedback": 0,
        "auto_closed": 0,
    }


def test_a_reopened_incident_leaves_the_count_and_its_latest_close_counts(api, writer, reader):
    record = analysed(api, writer, 7)
    incident_id = record["result"]["incident_id"]
    close(api, writer, incident_id, "false_alarm")
    reopened = api.post(
        f"/api/v1/incidents/{incident_id}/status",
        headers=writer,
        json={"target": "open", "expected_revision": 3, "reason": "Arıza tekrarladı"},
    )
    assert reopened.status_code == 200
    assert api.get("/api/v1/feedback", headers=reader).json()["closed"] == 0
    assert close(api, writer, incident_id, "confirmed", revision=4).status_code == 200
    summary = api.get("/api/v1/feedback", headers=reader).json()
    assert summary["closed"] == 1 and summary["confirmed"] == 1 and summary["false_alarm"] == 0


def test_feedback_does_not_change_the_analysis(api, writer, reader):
    record = analysed(api, writer, 3)
    incident_id = record["result"]["incident_id"]
    close(api, writer, incident_id, "false_alarm")
    stored = api.get(f"/api/v1/runs/{record['run_id']}", headers=reader).json()
    assert stored == record
    replay = api.post(f"/api/v1/runs/{record['run_id']}/replay", headers=writer).json()
    assert replay["matches"] and replay["record"]["result"]["report"] == record["result"]["report"]
    assert replay["record"]["policy"] == record["policy"]
    # A fresh analysis of the same window gives the same result as before the feedback.
    again = api.post("/api/v1/analyses", headers=writer, json={"request": record["request"]}).json()
    assert again["result"]["report"] == record["result"]["report"]


def test_reader_cannot_close_with_feedback(api, writer, reader):
    record = analysed(api, writer, 5)
    response = api.post(
        f"/api/v1/incidents/{record['result']['incident_id']}/status",
        headers=reader,
        json={"target": "closed", "expected_revision": 1, "reason": "x", "outcome": "confirmed"},
    )
    assert response.status_code == 403


def test_repository_refuses_an_outcome_on_other_transitions():
    with pytest.raises(ValueError, match="only when an incident is closed"):
        Transition(
            incident_id="INC-x",
            target=IncidentStatus.INVESTIGATING,
            expected_revision=1,
            actor="t",
            reason="x",
            outcome="confirmed",
        )


def test_a_schema_1_database_is_upgraded_in_place_and_keeps_its_records(tmp_path, request_factory):
    from canovatwin.history import HistoryService

    path = tmp_path / "history.sqlite3"
    with SQLiteRepository(path, create=True) as repo:
        record = HistoryService(repo).analyze(request_factory(Scenario.FAN_LOSS))
        repo.transition(
            Transition(
                incident_id=record.result.incident_id,
                target=IncidentStatus.INVESTIGATING,
                expected_revision=1,
                actor="t",
                reason="x",
            )
        )
        repo.transition(
            Transition(
                incident_id=record.result.incident_id,
                target=IncidentStatus.CLOSED,
                expected_revision=2,
                actor="t",
                reason="closed before feedback existed",
            )
        )
    # Turn it back into a schema-1 database, as written by application 0.22.0.
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("ALTER TABLE audit_events DROP COLUMN outcome")
        connection.execute("PRAGMA user_version=1")
    with SQLiteRepository(path, read_only=True) as repo:
        assert repo.get_run(record.run_id) == record
        assert all(event.outcome is None for event in repo.audit(record.result.incident_id))
        summary = repo.feedback_summary()
        assert summary.closed == 1 and summary.without_feedback == 1
    with closing(sqlite3.connect(path)) as connection, connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
    with SQLiteRepository(path) as repo:
        assert repo.get_run(record.run_id) == record
        assert repo.feedback_summary().without_feedback == 1
        assert HistoryService(repo).replay(record.run_id).matches
    with closing(sqlite3.connect(path)) as connection, connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)
        columns = [row[1] for row in connection.execute("PRAGMA table_info(audit_events)")]
        assert columns[-1] == "outcome"


def test_the_queue_route_and_feedback_leave_clear_results_out(api, writer, reader):
    """Buyer round 3 (A1): a clear result is closed on creation and stays out of the queue."""
    clear = api.post(
        "/api/v1/analyses/scenario",
        headers=writer,
        json={"scenario": "normal", "count": 120, "seed": 1, "profile": "core6"},
    ).json()
    fault = analysed(api, writer, 2)
    assert clear["result"]["report"]["status"] == "clear"
    queue = api.get("/api/v1/incidents?pending=true", headers=reader).json()["items"]
    assert [item["incident_id"] for item in queue] == [fault["result"]["incident_id"]]
    everything = api.get("/api/v1/incidents", headers=reader).json()["items"]
    closed = next(item for item in everything if item["incident_id"] == clear["result"]["incident_id"])
    assert closed["status"] == "closed" and closed["auto_closed"] is True
    assert api.get("/api/v1/incidents?pending=maybe", headers=reader).status_code == 422
    summary = api.get("/api/v1/feedback", headers=reader).json()
    assert (summary["closed"], summary["auto_closed"], summary["without_feedback"]) == (0, 1, 0)
