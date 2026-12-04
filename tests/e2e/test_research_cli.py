import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from canovatwin.cli import main
from canovatwin.contracts import AnalysisRequest, ResearchInputs
from canovatwin.formatting import SELF_CONSISTENCY_NOTE, model_check_is_self_consistent, render_text
from canovatwin.history import HistoryService
from canovatwin.knowledge import demo_documents
from canovatwin.operating import GenerationMetadata, OperatingConditions, generate_operating_case
from canovatwin.persistence.sqlite import SQLiteRepository
from canovatwin.telemetry import Scenario


def invoke(monkeypatch, capsys, args):
    monkeypatch.setattr(sys, "argv", ["canovatwin", *args])
    code = main()
    return code, capsys.readouterr()


@pytest.mark.parametrize(("profile", "count"), [("core6", 6), ("mvp12", 10)])
def test_profiles_can_be_selected(monkeypatch, capsys, profile, count):
    code, out = invoke(
        monkeypatch, capsys, ["--profile", profile, "--scenario", "fan_loss", "--format", "json"]
    )
    assert code == 0
    run = json.loads(out.out)
    assert len(run["trace"]) == count
    assert (run["report"]["research"] is not None) == (profile == "mvp12")


def test_user_document_file_and_replay_are_snapshotted(tmp_path, monkeypatch, capsys):
    docs = tmp_path / "knowledge.json"
    docs.write_text(
        json.dumps(
            [
                {
                    "document_id": "USER-FAN",
                    "title": "Fan reference",
                    "version": "1",
                    "content": "fan airflow command feedback",
                }
            ]
        )
    )
    db = tmp_path / "history.sqlite3"
    code, out = invoke(
        monkeypatch,
        capsys,
        ["--scenario", "fan_loss", "--knowledge", str(docs), "--db", str(db), "--format", "json"],
    )
    assert code == 0
    original = json.loads(out.out)
    assert original["result"]["report"]["research"]["document_hits"][0]["document_id"] == "USER-FAN"
    docs.write_text("not JSON anymore")
    code, out = invoke(
        monkeypatch, capsys, ["history", "replay", original["run_id"], "--db", str(db), "--format", "json"]
    )
    assert code == 0 and json.loads(out.out)["matches"]


@pytest.mark.parametrize("problem", ["bad_json", "too_large", "core_profile", "wrong_hash"])
def test_bad_knowledge_input_is_rejected_without_creating_database(tmp_path, monkeypatch, capsys, problem):
    path = tmp_path / "knowledge.json"
    if problem == "too_large":
        path.write_text("x" * 200001)
    elif problem == "bad_json":
        path.write_text("private-source-content")
    else:
        path.write_text(
            json.dumps(
                [
                    {
                        "document_id": "x",
                        "title": "Fan",
                        "version": "1",
                        "content": "fan",
                        "content_hash": "0" * 64 if problem == "wrong_hash" else "",
                    }
                ]
            )
        )
    db = tmp_path / "never-created.sqlite3"
    args = ["--scenario", "fan_loss", "--knowledge", str(path), "--db", str(db)]
    if problem == "core_profile":
        args += ["--profile", "core6"]
    code, out = invoke(monkeypatch, capsys, args)
    assert code == 2 and not db.exists()
    assert "private-source-content" not in out.err


def test_explicit_request_is_not_augmented_from_live_sources(request_factory, tmp_path, monkeypatch, capsys):
    request = request_factory().model_copy(update={"research": ResearchInputs()})
    path = tmp_path / "request.json"
    path.write_text(request.model_dump_json())
    db = tmp_path / "history.sqlite3"
    code, out = invoke(monkeypatch, capsys, ["--input", str(path), "--db", str(db), "--format", "json"])
    assert code == 0
    record = json.loads(out.out)
    assert record["request"]["research"]["documents"] == []
    with SQLiteRepository(db, read_only=True) as repo:
        assert repo.get_run(record["run_id"]).request == request
    code, _ = invoke(monkeypatch, capsys, ["--input", str(path), "--profile", "mvp12"])
    assert code == 2


def test_reference_generator_model_error_is_labelled_self_consistency(monkeypatch, capsys):
    """The CLI generator shares D06's equation, so its tiny error is not a validation."""
    code, out = invoke(monkeypatch, capsys, ["--scenario", "cooling_loss"])
    assert code == 0
    model_line = next(line for line in out.out.splitlines() if line.startswith("Model hatası:"))
    assert "MAE=" in model_line and "True" not in model_line
    assert "Not: Bu pencere referans üreticiyle" in out.out
    assert "öz-tutarlılıktır, doğrulama değil" in out.out
    assert "dynamic-1.1" in out.out


def test_records_from_the_dynamic_twin_carry_no_self_consistency_note():
    start = datetime(2026, 12, 1, tzinfo=UTC)
    for version, noted in (("dynamic-1.1", False), ("dynamic-1.0", True)):
        metadata = GenerationMetadata(
            generator_version=version,
            scenario=Scenario.FAN_LOSS,
            count=120,
            seed=7,
            start=start,
            conditions=OperatingConditions(),
        )
        case = generate_operating_case(metadata)
        request = AnalysisRequest(
            window=case.window,
            as_of=case.observation_time,
            research=ResearchInputs(documents=demo_documents()),
        )
        with (
            tempfile.TemporaryDirectory() as folder,
            SQLiteRepository(Path(folder) / "h.sqlite3", create=True) as repo,
        ):
            record = HistoryService(repo).analyze(request, generation=metadata)
        assert model_check_is_self_consistent(record) is noted
        text = render_text(record.result, self_consistency=model_check_is_self_consistent(record))
        assert (SELF_CONSISTENCY_NOTE in text) is noted
