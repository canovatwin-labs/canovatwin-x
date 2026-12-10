"""Exercise an installed API over real loopback HTTP; all temporary resources are cleaned up."""

import argparse
import json
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from canovatwin.api.settings import initialize_config
from canovatwin.telemetry import Scenario


class PanelAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "script":
            assert attributes.get("src"), "Panel must not contain inline scripts"
            self.paths.append(attributes["src"])
        if tag == "link" and attributes.get("rel") in ("stylesheet", "icon"):
            self.paths.append(attributes["href"])


def verify() -> dict:
    with TemporaryDirectory(prefix="CanovaTwin API test ") as temporary:
        directory = Path(temporary)
        config = directory / "api.json"
        initialize_config(config)
        private = json.loads(config.read_text())
        with socket.socket() as available:
            available.bind(("127.0.0.1", 0))
            private["port"] = available.getsockname()[1]
        config.write_text(json.dumps(private))
        base = f"http://127.0.0.1:{private['port']}"
        with (directory / "server.log").open("w") as log:
            server = subprocess.Popen(
                [sys.executable, "-I", "-m", "canovatwin.api.server", "--config", str(config)],
                cwd=directory,
                stdout=log,
                stderr=log,
            )
            try:
                deadline = monotonic() + 15
                while True:
                    try:
                        with urlopen(base + "/health", timeout=0.5) as response:
                            assert response.status == 200
                        break
                    except (URLError, TimeoutError):
                        if server.poll() is not None or monotonic() > deadline:
                            raise RuntimeError("Local API did not become ready") from None
                        sleep(0.05)

                def call(method, path, body=None, role="write", expected=200):
                    headers = {}
                    if role:
                        headers["Authorization"] = "Bearer " + private[role + "_token"]
                    data = None
                    if body is not None:
                        data = json.dumps(body).encode()
                        headers["Content-Type"] = "application/json"
                    request = Request(base + path, data=data, headers=headers, method=method)
                    try:
                        response = urlopen(request, timeout=10)
                    except HTTPError as error:
                        response = error
                    with response:
                        status = response.status
                        value = json.loads(response.read())
                    if status != expected:
                        raise RuntimeError(f"{method} {path}: HTTP {status}, expected {expected}")
                    return value

                call("GET", "/api/v1/incidents", role=None, expected=401)
                assert call("GET", "/api/v1/session", role="read")["role"] == "reader"
                assert call("GET", "/api/v1/session", role="write")["role"] == "writer"
                with urlopen(base + "/panel/", timeout=5) as response:
                    assert response.status == 200
                    assert "script-src 'self'" in response.headers["content-security-policy"]
                    assert response.headers["cache-control"] == "no-store"
                    markup = response.read().decode()
                parser = PanelAssets()
                parser.feed(markup)
                assert len(parser.paths) >= 3
                for path in parser.paths:
                    assert path.startswith("/panel/assets/")
                    with urlopen(base + path, timeout=5) as response:
                        asset = response.read()
                        assert response.status == 200 and asset
                        assert private["read_token"].encode() not in asset
                        assert private["write_token"].encode() not in asset
                call("POST", "/api/v1/analyses/scenario", {}, role="read", expected=403)
                ready = call("GET", "/api/v1/health", role="read")
                assert ready["application_version"] == version("canovatwin-x") == "0.27.0"
                assert ready["engine_version"] == "0.13.0"
                assert len(call("GET", "/api/v1/agents", role="read")) == 36
                first = last = None
                for profile in ("core6", "mvp12"):
                    for scenario in Scenario:
                        record = call(
                            "POST",
                            "/api/v1/analyses/scenario",
                            {
                                "scenario": scenario.value,
                                "profile": profile,
                                "start": "2026-10-28T00:00:00Z",
                                "capture_history": False,
                            },
                            expected=201,
                        )
                        assert record["result"]["status"] == "completed"
                        assert record["result"]["commands"] == [] and record["result"]["llm_calls"] == 0
                        first = first or record
                        last = record
                for workload in ("steady", "cyclic", "batch"):
                    for scenario in Scenario:
                        dynamic = call(
                            "POST",
                            "/api/v1/analyses/scenario",
                            {
                                "scenario": scenario.value,
                                "count": 360,
                                "conditions": {"workload": workload},
                                "capture_history": False,
                            },
                            expected=201,
                        )
                        assert dynamic["result"]["status"] == "completed"
                        assert dynamic["generation"]["conditions"]["workload"] == workload
                        assert "generation" not in dynamic["request"]
                dynamic_replay = call("POST", f"/api/v1/runs/{dynamic['run_id']}/replay", expected=201)
                assert dynamic_replay["matches"]
                assert dynamic_replay["record"]["generation"] == dynamic["generation"]
                direct = call("POST", "/api/v1/analyses", {"request": first["request"]}, expected=201)
                assert direct["request"] == first["request"]
                external_claim = json.loads(json.dumps(first["request"]))
                external_claim["window"]["source"] = "declared_external"
                call("POST", "/api/v1/analyses", {"request": external_claim}, expected=422)
                incident = last["result"]["incident_id"]
                for revision, target, outcome in (
                    (1, "investigating", {}),
                    (2, "closed", {"outcome": "unknown"}),
                ):
                    call(
                        "POST",
                        f"/api/v1/incidents/{incident}/status",
                        {
                            "target": target,
                            "expected_revision": revision,
                            "reason": "Loopback HTTP test",
                            **outcome,
                        },
                        expected=200,
                    )
                feedback = call("GET", "/api/v1/feedback", role="read")
                assert feedback["closed"] == 1 and feedback["unknown"] == 1
                coverage = call("GET", f"/api/v1/runs/{last['run_id']}/coverage", role="read")
                assert len(coverage["classes"]) == 10
                rows = "\n".join(
                    f"2026-10-30T00:00:{second:02d}+00:00,{22 + second / 100},{22.1 + second / 100}"
                    for second in range(10)
                )
                csv_body = {
                    "csv": "zaman,giris,referans\n" + rows + "\n",
                    "timestamp_column": "zaman",
                    "channels": {
                        "inlet_c": {"column": "giris", "unit": "degC"},
                        "reference_inlet_c": {"column": "referans", "unit": "degC"},
                    },
                }
                uploaded = call("POST", "/api/v1/analyses/csv", csv_body, expected=201)
                assert uploaded["request"]["window"]["source"] == "declared_external"
                assert len(uploaded["request"]["window"]["unmeasured"]) == 9
                # Application 0.25.0: uploads go to the site asset by default.
                assert uploaded["request"]["window"]["asset_id"] == "site-upload-01"
                rejected = call(
                    "POST", "/api/v1/analyses/csv", {**csv_body, "timestamp_column": "saat"}, expected=422
                )
                assert rejected["error"]["code"] == "CSV_REJECTED"
                assert rejected["error"]["message"].startswith("Eşlenen sütun CSV'de yok")
                call("POST", "/api/v1/analyses/csv", csv_body, role="read", expected=403)
                replay = call("POST", f"/api/v1/runs/{last['run_id']}/replay", expected=201)
                assert replay["matches"] and replay["record"]["request"] == last["request"]
                summary = call("GET", f"/api/v1/incidents/{incident}", role="read")
                assert summary["status"] == "closed" and summary["revision"] == 4
                assert call("GET", f"/api/v1/runs/{last['run_id']}", role="read") == last
                assert len(call("GET", f"/api/v1/incidents/{incident}/runs", role="read")["items"]) == 2
                assert len(call("GET", f"/api/v1/incidents/{incident}/audit", role="read")["items"]) == 5
                call(
                    "POST",
                    f"/api/v1/incidents/{incident}/status",
                    {"target": "open", "expected_revision": 3, "reason": "Stale"},
                    expected=409,
                )
                call("POST", "/api/v1/analyses/scenario", {"count": "120"}, expected=422)

                def concurrent(index):
                    return call(
                        "POST",
                        "/api/v1/analyses/scenario",
                        {"start": "2026-10-29T00:00:00Z", "capture_history": False},
                        expected=201,
                    )

                with ThreadPoolExecutor(max_workers=4) as pool:
                    records = list(pool.map(concurrent, range(4)))
                assert len({record["run_id"] for record in records}) == 4
                identifier = records[0]["result"]["incident_id"]
                assert call("GET", f"/api/v1/incidents/{identifier}", role="read")["run_count"] == 4
                for delivery in ("ordered", "jitter", "outage"):
                    stream = call(
                        "POST",
                        "/api/v1/analyses/stream",
                        {"delivery": delivery, "start": "2026-10-31T00:00:00Z"},
                        expected=201,
                    )
                    experiment = stream["stream_experiment"]
                    assert experiment["window"] == stream["request"]["window"]
                    assert stream["result"]["commands"] == [] and stream["result"]["llm_calls"] == 0
                    replay = call("POST", f"/api/v1/runs/{stream['run_id']}/replay", expected=201)
                    assert replay["matches"]
                    assert replay["record"]["stream_experiment"] == experiment
                call("POST", "/api/v1/analyses/stream", {}, role="read", expected=403)
                assets = call("GET", "/api/v1/assets?configured_only=true", role="read")
                assert [item["asset_id"] for item in assets["items"]] == [
                    "site-upload-01",
                    "synthetic-unit-01",
                    "synthetic-unit-02",
                ]
                site = next(item for item in assets["items"] if item["asset_id"] == "site-upload-01")
                assert site["definition"]["source"] == "site" and site["definition"]["model"] is None
                call("POST", "/api/v1/analyses/scenario", {"asset_id": "site-upload-01"}, expected=422)
                # Application 0.25.0: the review queue leaves out incidents closed on creation.
                every = call("GET", "/api/v1/incidents?limit=100", role="read")["items"]
                queue = call("GET", "/api/v1/incidents?limit=100&pending=true", role="read")["items"]
                assert [item for item in every if item["status"] != "closed"] == queue
                assert any(item["auto_closed"] for item in every)
                assert all(not item["auto_closed"] for item in queue)
                second = call(
                    "POST", "/api/v1/analyses/stream", {"asset_id": "synthetic-unit-02"}, expected=201
                )
                assert second["request"]["window"]["asset_id"] == "synthetic-unit-02"
                detail = call("GET", "/api/v1/assets/detail?asset_id=synthetic-unit-02", role="read")
                assert detail["asset"]["run_count"] == 1
                assert detail["asset"]["latest_run_id"] == second["run_id"]
                filtered = call("GET", "/api/v1/incidents?asset_id=synthetic-unit-02", role="read")
                assert len(filtered["items"]) == 1 and filtered["items"][0]["asset_id"] == "synthetic-unit-02"
                replay_second = call("POST", f"/api/v1/runs/{second['run_id']}/replay", expected=201)
                assert replay_second["matches"]
                call("POST", "/api/v1/analyses/scenario", {"asset_id": "unknown"}, expected=422)
                comparison_path = f"/api/v1/comparisons?baseline={second['run_id']}&candidate={replay_second['record']['run_id']}"
                compared = call("GET", comparison_path, role="read")
                assert compared["differing_inputs"] == []
                assert compared["same_measurement_timestamps"] is True
                assert len(compared["channels"]) == 11
                assert all(channel["mean_delta"] == 0 for channel in compared["channels"])
                call("GET", comparison_path, role=None, expected=401)
                call(
                    "GET",
                    f"/api/v1/comparisons?baseline={stream['run_id']}&candidate={second['run_id']}",
                    role="read",
                    expected=409,
                )
                archive = call("GET", "/api/v1/assets/runs?asset_id=synthetic-unit-02&limit=1", role="read")
                assert archive["items"][0]["run_id"] == replay_second["record"]["run_id"]
                assert (
                    len(
                        call("GET", "/api/v1/assets/runs?asset_id=synthetic-unit-02&offset=1", role="read")[
                            "items"
                        ]
                    )
                    == 1
                )
                schema = call("GET", "/openapi.json", role=None)
                assert schema["info"]["version"] == "0.27.0"
                assert len(schema["paths"]) == 21
                return {
                    "application_version": "0.27.0",
                    "engine_version": "0.13.0",
                    "scenario_profile_checks": 22,
                    "dynamic_scenario_workload_checks": 33,
                    "concurrent_writes": 4,
                    "stream_delivery_checks": 3,
                    "asset_isolation_checks": True,
                    "read_only_comparison_checks": True,
                    "panel_assets": len(parser.paths),
                    "checks": [
                        "authentication",
                        "reader/writer separation",
                        "strict JSON",
                        "history",
                        "lifecycle",
                        "replay",
                        "revision conflict",
                        "concurrent persistence",
                        "OpenAPI",
                        "technician feedback",
                        "channel coverage",
                        "CSV upload",
                        "site asset",
                        "review queue",
                    ],
                    "result": "passed",
                }
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(
        "Real loopback API checks passed: 22 reference + 33 dynamic combinations, three transport profiles, auth, history, lifecycle, replay and four concurrent writes."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
