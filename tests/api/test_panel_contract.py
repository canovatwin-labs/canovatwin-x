import http.client
import json
import re
from pathlib import Path

import pytest

from canovatwin.api.app import create_app
from canovatwin.persistence.models import RecordedAnalysis

ROOT = Path(__file__).resolve().parents[2]


def test_panel_openapi_snapshot_tracks_actual_source_api(api):
    saved = json.loads((ROOT / "web/openapi.json").read_text())
    assert saved == api.get("/openapi.json").json(), "Refresh the panel contract with npm run types"


@pytest.mark.parametrize(
    ("too_large", "unprocessable"),
    [
        ("Request Entity Too Large", "Unprocessable Entity"),  # Python 3.12
        ("Content Too Large", "Unprocessable Content"),  # Python 3.13+
    ],
)
def test_openapi_contract_is_independent_of_python_reason_phrases(
    api_settings, monkeypatch, too_large, unprocessable
):
    monkeypatch.setitem(http.client.responses, 413, too_large)
    monkeypatch.setitem(http.client.responses, 422, unprocessable)
    schema = create_app(api_settings).openapi()
    assert schema == json.loads((ROOT / "web/openapi.json").read_text())
    assert not api_settings.database.exists()


def test_ui_fixtures_are_valid_synthetic_records_not_invented_shapes():
    fixture = json.loads((ROOT / "web/tests/fixtures/panel.json").read_text())
    for key in ("record", "blocked", "insufficient"):
        record = RecordedAnalysis.model_validate_json(json.dumps(fixture[key]))
        assert record.request.window.source == "synthetic"
        assert record.result.commands == () and record.result.llm_calls == 0
    assert fixture["blocked"]["result"]["report"] is None
    assert fixture["insufficient"]["result"]["report"]["status"] == "insufficient_data"


def test_panel_csv_channels_and_units_match_the_dataset_validator():
    from canovatwin.dataset_intake.models import CHANNEL_UNITS
    from canovatwin.dataset_intake.upload import MAX_UPLOAD_BYTES
    from canovatwin.dataset_intake.validator import MAX_ROWS

    source = (ROOT / "web/src/CsvUpload.tsx").read_text()
    rows = re.findall(r"\['(\w+)', '[^']+', \[([^\]]+)\]\]", source)
    panel = {name: tuple(re.findall(r"'([^']+)'", units)) for name, units in rows}
    assert panel == CHANNEL_UNITS
    assert f"CSV_MAX_BYTES = {MAX_UPLOAD_BYTES:_}" in source
    assert f"en çok {MAX_ROWS:,} satır".replace(",", ".") in source


def test_panel_analysis_defaults_are_the_engine_defaults():
    from canovatwin.assets import AssetAnalysis
    from canovatwin.policy import Policy

    source = (ROOT / "web/src/Assets.tsx").read_text()
    block = re.search(r"ANALYSIS_DEFAULTS = \{(.*?)\} as const", source, re.S).group(1)
    panel = {
        name: None if value == "null" else float(value)
        for name, value in re.findall(r"(\w+): ([\w.]+)", block)
    }
    fields = Policy.model_fields
    assert panel == {name: fields[name].default for name in AssetAnalysis.model_fields}


def test_panel_upload_limits_and_zone_match_the_api():
    from canovatwin.api.models import CSVBody
    from canovatwin.timezones import load_zone

    source = (ROOT / "web/src/CsvUpload.tsx").read_text()
    limit = next(m.le for m in CSVBody.model_fields["count"].metadata if hasattr(m, "le"))
    assert f"CSV_MAX_ANALYZED = {limit};" in source
    zone = re.search(r"DEFAULT_ZONE = '([^']+)'", source).group(1)
    assert load_zone(zone).key == "Europe/Istanbul"


def test_panel_partial_fixture_is_a_real_replayable_upload(tmp_path):
    """web/tests/fixtures/partial.json came out of the 0.10.0 engine through the CSV route."""
    from canovatwin.history import HistoryService
    from canovatwin.persistence.sqlite import SQLiteRepository

    record = RecordedAnalysis.model_validate_json((ROOT / "web/tests/fixtures/partial.json").read_text())
    assert record.engine_version == "0.10.0" and record.request.window.source == "declared_external"
    assert record.upload.total_rows == 240 and record.upload.analyzed_rows == 180
    assert record.result.report.status == "needs_review" and record.result.report.hypotheses == ()
    with SQLiteRepository(tmp_path / "fixture.sqlite3", create=True) as repo:
        repo.save(record)
        assert HistoryService(repo).replay(record.run_id).matches


def test_panel_partial_site_fixtures_are_real_replayable_uploads(tmp_path):
    """web/tests/fixtures/partial-site.json: three 4-channel site files (180 rows each) that
    came out of the 0.11.0 engine through the CSV route, onto the default site asset."""
    from canovatwin.history import HistoryService
    from canovatwin.persistence.sqlite import SQLiteRepository

    fixture = json.loads((ROOT / "web/tests/fixtures/partial-site.json").read_text())
    expected = {
        "calm": ("insufficient_data", ["PARTIAL_CLEAR", "QUALITY_UNMEASURED_CHANNELS"]),
        "capacity": (
            "needs_review",
            ["MEASURED_TEMPERATURE_RISE", "COOLING_CAPACITY_LIMIT", "QUALITY_UNMEASURED_CHANNELS"],
        ),
        "load": (
            "needs_review",
            ["MEASURED_TEMPERATURE_RISE", "MEASURED_LOAD_INCREASE", "QUALITY_UNMEASURED_CHANNELS"],
        ),
    }
    assert sorted(fixture) == sorted(expected)
    with SQLiteRepository(tmp_path / "fixture.sqlite3", create=True) as repo:
        for key, (status, codes) in expected.items():
            record = RecordedAnalysis.model_validate_json(json.dumps(fixture[key]))
            assert record.engine_version == "0.11.0" and record.request.window.asset_id == "site-upload-01"
            assert record.upload.total_rows == record.upload.analyzed_rows == 180
            assert record.result.report.status == status and record.result.report.hypotheses == ()
            assert [o.code for o in record.result.report.observations] == codes
            repo.save(record)
            assert HistoryService(repo).replay(record.run_id).matches
