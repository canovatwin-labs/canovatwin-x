"""Signature features, packaged model integrity, decisions, datasets and training."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from canovatwin.learning import cli as train_cli
from canovatwin.learning.dataset import (
    DatasetRow,
    DatasetSpec,
    SplitSeeds,
    generate_window,
    iter_rows,
    read_jsonl,
    write_jsonl,
)
from canovatwin.learning.features import FEATURE_NAMES, extract_features, supports
from canovatwin.learning.model import (
    ARTIFACT_NAME,
    ARTIFACT_SHA256,
    SIGNATURE_CLASSES,
    DecisionPolicy,
    SignatureModel,
    SignatureScore,
    canonical_bytes,
    decide,
    load_model,
    parse_artifact,
    score_features,
)
from canovatwin.learning.training import TrainingConfig, train
from canovatwin.operating import (
    ExperimentVariation,
    GenerationMetadata,
    OperatingConditions,
    generate_experiment_case,
)
from canovatwin.telemetry import Scenario

ROOT = Path(__file__).resolve().parents[2]
START = datetime(2026, 1, 1, tzinfo=UTC)
FAST = TrainingConfig(hidden=(16,), l2=(1e-3,), max_epochs=300, patience=100)


def small_spec(train=360, validation=120, test=120, **changes) -> DatasetSpec:
    return DatasetSpec(
        dataset_id="unit",
        seeds={
            "train": SplitSeeds(first=50_000_000, count=train),
            "validation": SplitSeeds(first=51_000_000, count=validation),
            "test": SplitSeeds(first=52_000_000, count=test),
        },
        **changes,
    )


def twin(scenario: Scenario, *, workload="cyclic", severity=1.0, seed=7, count=300):
    metadata = GenerationMetadata(
        scenario=scenario,
        count=count,
        seed=seed,
        start=START,
        conditions=OperatingConditions(workload=workload),
    )
    return generate_experiment_case(metadata, ExperimentVariation(severity=severity, onset_fraction=0.3))


def features_of(case):
    return extract_features(case.window.samples, nominal_airflow_m3s=2.5, nominal_cooling_kw=10.0)


def test_features_are_deterministic_named_and_finite():
    case = twin(Scenario.FAN_LOSS)
    first, second = features_of(case), features_of(case)
    assert first == second
    assert len(first) == len(FEATURE_NAMES) == len(set(FEATURE_NAMES))
    assert all(value == value and abs(value) < 1e6 for value in first)


def test_features_refuse_incomplete_or_short_windows():
    case = twin(Scenario.SENSOR_MISSING)
    assert not supports(case.window.samples)
    with pytest.raises(ValueError):
        features_of(case)
    assert not supports(twin(Scenario.NORMAL).window.samples[:8])


def test_lag_compensated_fan_map_separates_capacity_loss_from_drive_mismatch():
    index = {name: i for i, name in enumerate(FEATURE_NAMES)}
    loss = features_of(twin(Scenario.FAN_LOSS, severity=0.7))
    mismatch = features_of(twin(Scenario.FAN_MISMATCH, severity=0.7))
    assert loss[index["fan_map_identified_half"]] == mismatch[index["fan_map_identified_half"]] == 1.0
    # Capacity loss scales the fan map (gain 1-0.55s, no offset); a drive mismatch pulls it
    # toward a fixed 20 % speed (gain 1-s, offset 0.2s). Both are recovered from telemetry.
    assert loss[index["fan_map_gain_half"]] == pytest.approx(1 - 0.55 * 0.7, abs=0.02)
    assert abs(loss[index["fan_map_offset_half"]]) < 0.01
    assert mismatch[index["fan_map_gain_half"]] == pytest.approx(1 - 0.7, abs=0.02)
    assert mismatch[index["fan_map_offset_half"]] == pytest.approx(0.2 * 0.7, abs=0.01)
    assert abs(loss[index["fan_dynamics_offset"]]) < 0.03 < mismatch[index["fan_dynamics_offset"]]


def test_packaged_model_loads_with_pinned_digest_and_matching_features():
    model = load_model()
    raw = (ROOT / "src/canovatwin/learning/models" / ARTIFACT_NAME).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ARTIFACT_SHA256
    assert model.feature_names == FEATURE_NAMES
    assert set(model.classes) == set(SIGNATURE_CLASSES)
    metrics = model.training["metrics"]["test"]
    assert metrics["windows"] >= 1000


def test_tampered_or_malformed_artifacts_are_refused():
    raw = (ROOT / "src/canovatwin/learning/models" / ARTIFACT_NAME).read_bytes()
    payload = json.loads(raw)
    payload["layers"][0]["bias"][0] += 1e-6
    with pytest.raises(ValueError, match="integrity"):
        parse_artifact(canonical_bytes(payload), expected_sha256=ARTIFACT_SHA256)
    broken = json.loads(raw)
    broken["mean"] = broken["mean"][:-1]
    with pytest.raises(ValidationError):
        parse_artifact(canonical_bytes(broken), expected_sha256=None)
    swapped = json.loads(raw)
    swapped["feature_names"][0] = "renamed"
    with pytest.raises(ValidationError):
        parse_artifact(canonical_bytes(swapped), expected_sha256=None)


def test_scores_are_probabilities_and_far_inputs_are_out_of_distribution():
    score = score_features(features_of(twin(Scenario.COOLING_LOSS)))
    assert abs(sum(score.probabilities.values()) - 1) < 1e-9
    assert max(score.probabilities, key=score.probabilities.get) == "cooling_loss"
    assert score.in_distribution
    far = score_features(tuple(1e6 for _ in FEATURE_NAMES))
    assert not far.in_distribution
    with pytest.raises(ValueError):
        score_features((0.0,))


def probabilities(**values):
    rest = (1 - sum(values.values())) / (len(SIGNATURE_CLASSES) - len(values))
    return SignatureScore(
        probabilities={name: values.get(name, rest) for name in SIGNATURE_CLASSES},
        max_abs_z=1,
        ood_z_limit=25,
    )


def test_decision_reports_ambiguous_faults_together_and_ranks_them():
    policy = DecisionPolicy(fault_threshold=0.5, candidate_threshold=0.8, report_threshold=0.3)
    assert decide(probabilities(normal=0.9), policy) == (False, ())
    alarm, ranked = decide(probabilities(normal=0.02, fan_loss=0.5, fan_mismatch=0.44), policy)
    assert alarm and [r.signature for r in ranked] == ["fan_loss", "fan_mismatch"]
    assert {r.assessment for r in ranked} == {"uncertain"}
    alarm, ranked = decide(probabilities(normal=0.01, cooling_loss=0.95), policy)
    assert [(r.signature, r.assessment) for r in ranked] == [("cooling_loss", "candidate")]
    # Diffuse fault mass still names the most likely fault rather than nothing.
    alarm, ranked = decide(probabilities(normal=0.2), policy)
    assert alarm and len(ranked) == 1


def test_decision_policy_rejects_inverted_thresholds():
    with pytest.raises(ValidationError):
        DecisionPolicy(fault_threshold=0.5, candidate_threshold=0.3, report_threshold=0.6)


def test_dataset_spec_rejects_overlapping_or_missing_splits():
    with pytest.raises(ValidationError):
        DatasetSpec(
            dataset_id="bad",
            seeds={
                "train": SplitSeeds(first=0, count=10),
                "validation": SplitSeeds(first=5, count=10),
                "test": SplitSeeds(first=100, count=10),
            },
        )
    with pytest.raises(ValidationError):
        DatasetSpec(dataset_id="bad", seeds={"train": SplitSeeds(first=0, count=10)})


@pytest.mark.parametrize("dataset", ["twin-dataset-v1.json", "twin-dataset-v2.json"])
@pytest.mark.parametrize("evaluation_manifest", ["synthetic-v1.json", "synthetic-v2.json"])
def test_training_seeds_never_touch_the_evaluation_manifest(dataset, evaluation_manifest):
    spec = DatasetSpec.model_validate_json((ROOT / "examples/training" / dataset).read_text())
    manifest = json.loads((ROOT / "examples/evaluation" / evaluation_manifest).read_text())
    evaluation = {case["seed"] for case in manifest["cases"]}
    used = {seed for part in spec.seeds.values() for seed in range(part.first, part.first + part.count)}
    assert not used & evaluation


def test_generation_is_deterministic_and_augmentation_keeps_gaps_and_labels():
    spec = small_spec()
    first = generate_window(spec, 50_000_003)
    second = generate_window(spec, 50_000_003)
    assert first[0] == second[0] and first[1].window == second[1].window
    plain = generate_window(small_spec(augmentation={"enabled": False}), 50_000_003)
    assert plain[0] == first[0] and plain[1].window != first[1].window
    assert plain[1].fault_labels == first[1].fault_labels


def test_rows_cover_classes_and_round_trip_through_jsonl(tmp_path):
    rows = list(iter_rows(small_spec(train=90), "train"))
    assert {row.label for row in rows} == set(SIGNATURE_CLASSES)
    path = tmp_path / "rows.jsonl"
    write_jsonl(rows, path)
    assert read_jsonl(path) == rows
    with pytest.raises(FileExistsError):
        write_jsonl(rows, path)
    lines = path.read_text().splitlines()
    path.write_text("\n".join([json.dumps({"header": {"feature_version": "other"}}), *lines[1:]]))
    with pytest.raises(ValueError):
        read_jsonl(path)


def test_training_selects_on_validation_and_reports_every_split():
    spec = small_spec()
    rows = [row for split in ("train", "validation", "test") for row in iter_rows(spec, split)]
    model, report = train(rows, model_id="unit-test", provenance={"spec": "unit"}, config=FAST)
    assert isinstance(model, SignatureModel)
    assert set(report["splits"]) == {"train", "validation", "test"}
    assert report["splits"]["test"]["classification"]["top1_accuracy"] > 0.6
    assert "site" not in report
    assert (
        model.training["metrics"]["test"]["windows"] == report["splits"]["test"]["classification"]["windows"]
    )
    with pytest.raises(ValueError):
        train([row for row in rows if row.split == "train"], model_id="x", provenance={}, config=FAST)
    with pytest.raises(ValueError, match="lacks classes"):
        train(
            [row for row in rows if row.split != "train" or row.label != "normal"],
            model_id="x",
            provenance={},
            config=FAST,
        )


def test_site_rows_are_weighted_and_scored_separately():
    spec = small_spec()
    rows = [row for split in ("train", "validation", "test") for row in iter_rows(spec, split)]
    site = [
        DatasetRow(split=row.split, seed=row.seed, label=row.label, features=row.features, source="site")
        for row in rows[::6]
    ]
    _, report = train(rows + site, model_id="unit-site", provenance={}, config=FAST)
    assert set(report["site"]) <= {"train", "validation", "test"}
    assert report["site"]["test"]["classification"]["windows"] == sum(r.split == "test" for r in site)


def test_cli_writes_reports_and_never_overwrites(tmp_path, monkeypatch, capsys):
    spec = tmp_path / "spec.json"
    spec.write_text(small_spec(train=180, validation=60, test=60).model_dump_json())
    monkeypatch.setattr(train_cli, "TrainingConfig", lambda: FAST)
    out = tmp_path / "run"
    assert train_cli.main([str(spec), "--output-dir", str(out)]) == 0
    assert {p.name for p in out.iterdir()} == {"dataset.jsonl", ARTIFACT_NAME, "report.json", "report.md"}
    digest = hashlib.sha256((out / ARTIFACT_NAME).read_bytes()).hexdigest()
    assert digest in (out / "report.md").read_text()
    assert "Test: top-1" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        train_cli.main([str(spec), "--output-dir", str(out)])


def test_cli_install_rewrites_artifact_and_digest_and_respects_site_gate(tmp_path, monkeypatch):
    package = tmp_path / "package"
    (package / "models").mkdir(parents=True)
    (package / "model.py").write_text('ARTIFACT_SHA256 = "' + "0" * 64 + '"\n')
    monkeypatch.setattr(train_cli, "_PACKAGE", package)
    monkeypatch.setattr(train_cli, "TrainingConfig", lambda: FAST)
    spec = tmp_path / "spec.json"
    spec.write_text(small_spec(train=180, validation=60, test=60).model_dump_json())
    gated = train_cli.main(
        [str(spec), "--output-dir", str(tmp_path / "gated"), "--install", "--min-site-test-macro-f1", "0.9"]
    )
    assert gated == 2 and not (package / "models" / ARTIFACT_NAME).exists()
    assert train_cli.main([str(spec), "--output-dir", str(tmp_path / "ok"), "--install"]) == 0
    installed = (package / "models" / ARTIFACT_NAME).read_bytes()
    assert hashlib.sha256(installed).hexdigest() in (package / "model.py").read_text()
