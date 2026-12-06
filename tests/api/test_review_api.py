"""API-level fixes from the external review: wall-clock windows and the one-command demo."""

import sys
from datetime import UTC, datetime, timedelta

import pytest


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/v1/analyses/scenario", {"scenario": "fan_loss", "count": 60}),
        (
            "/api/v1/analyses/scenario",
            {"scenario": "fan_loss", "count": 60, "conditions": {"workload": "steady"}},
        ),
        ("/api/v1/analyses/stream", {"scenario": "fan_loss", "count": 60, "delivery": "outage"}),
    ],
)
def test_api_runs_never_contain_future_measurements(api, writer, path, body):
    before = datetime.now(UTC)
    record = api.post(path, headers=writer, json=body)
    after = datetime.now(UTC)
    assert record.status_code == 201, record.text
    request = record.json()["request"]
    as_of = datetime.fromisoformat(request["as_of"])
    last = datetime.fromisoformat(request["window"]["samples"][-1]["timestamp"])
    assert before - timedelta(seconds=1) <= as_of <= after
    assert last <= as_of


def test_explicit_start_is_kept(api, writer):
    record = api.post(
        "/api/v1/analyses/scenario",
        headers=writer,
        json={"scenario": "normal", "count": 30, "start": "2026-01-01T00:00:00Z"},
    ).json()
    assert record["request"]["window"]["samples"][0]["timestamp"].startswith("2026-01-01T00:00:00")


# --- one-command demo ---------------------------------------------------------------------


def test_demo_seeds_once_and_prints_a_fragment_link(tmp_path, monkeypatch, capsys):
    import canovatwin.api.server as server

    opened, served = [], {}
    monkeypatch.setattr(server, "open_when_listening", lambda link, port: opened.append((link, port)))
    monkeypatch.setattr(server.uvicorn, "run", lambda app, **kwargs: served.update(kwargs))
    config = tmp_path / "demo" / "api-config.json"
    monkeypatch.setattr(sys, "argv", ["canovatwin-api", "demo", "--config", str(config)])
    assert server.main() == 0
    out = capsys.readouterr().out
    settings = server.load_settings(config)
    link = server.demo_link(settings)
    assert link in out and link.startswith("http://127.0.0.1:8000/panel/#access=")
    assert opened == [(link, 8000)]
    assert served == {"host": "127.0.0.1", "port": 8000, "access_log": False, "server_header": False}
    assert "5 sample analyses added" in out
    assert server.seed_demo(settings) == 0
    assert server.main(["demo", "--config", str(config), "--no-browser"]) == 0
    assert "0 sample analyses added" in capsys.readouterr().out
    assert opened == [(link, 8000)]


def test_demo_samples_end_in_the_past(tmp_path):
    import canovatwin.api.server as server
    from canovatwin.api.settings import initialize_config, load_settings
    from canovatwin.persistence.sqlite import SQLiteRepository

    config = tmp_path / "api-config.json"
    initialize_config(config)
    settings = load_settings(config)
    assert server.seed_demo(settings) == len(server.DEMO_RECORDS) == 5
    with SQLiteRepository(settings.database) as repo:
        incidents = repo.list_incidents(limit=10)
        assert len(incidents) == 5
        for incident in incidents:
            record = repo.get_run(incident.latest_run_id)
            assert record.request.window.samples[-1].timestamp <= datetime.now(UTC)
        # Every synthetic catalog asset has a record; the site asset waits for an upload.
        inventory = {
            item.asset_id: item for item in repo.asset_inventory(("synthetic-unit-01", "synthetic-unit-02"))
        }
        assert inventory["synthetic-unit-01"].run_count == 4 and inventory["synthetic-unit-02"].run_count == 1
        second = repo.list_incidents(asset_id="synthetic-unit-02")[0]
        assert second.latest_report_status == "clear"
        # Buyer round 3 (A1): the two clear samples are closed on creation, so the queue
        # holds only the three that need a look.
        queue = repo.list_incidents(limit=10, pending=True)
        assert len(queue) == 3 and all(item.latest_report_status != "clear" for item in queue)
        assert all(item.auto_closed for item in incidents if item.latest_report_status == "clear")
        assert repo.feedback_summary().auto_closed == 2
        assert repo.get_run(second.latest_run_id).generation.conditions.workload == "batch"
        # The fan loss is recorded last and leads the lists, with its cause named.
        assert incidents[0].latest_fault_code == "FAULT_F01"


def test_browser_opens_only_after_the_server_listens(monkeypatch):
    import canovatwin.api.server as server

    attempts, opened = [], []

    def connect(address, timeout):
        attempts.append(address)
        if len(attempts) < 3:
            raise ConnectionRefusedError
        return type("Socket", (), {"close": lambda self: None})()

    monkeypatch.setattr(server.socket, "create_connection", connect)
    monkeypatch.setattr(server, "sleep", lambda seconds: None)
    monkeypatch.setattr(server.webbrowser, "open", opened.append)
    threads = []
    monkeypatch.setattr(
        server.threading,
        "Thread",
        lambda target, **kwargs: threads.append(target) or type("T", (), {"start": lambda self: None})(),
    )
    server.open_when_listening("http://127.0.0.1:9000/panel/", 9000)
    assert opened == []
    threads[0]()
    assert opened == ["http://127.0.0.1:9000/panel/"]
    assert attempts == [("127.0.0.1", 9000)] * 3
