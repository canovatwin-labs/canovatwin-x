"""The learned signature path end to end: evidence, verification, fallback and accuracy."""

import hashlib
import json
import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from canovatwin.analysis import signature as signature_module
from canovatwin.analysis.evidence import verify
from canovatwin.analysis.quality import check_quality
from canovatwin.analysis.signals import analyze_signals
from canovatwin.contracts import AnalysisRequest, FaultCode, SignalResult
from canovatwin.dataset_intake.models import CHANNEL_UNITS, Channel, DatasetManifest, Partition
from canovatwin.learning.dataset import DatasetSpec, SplitSeeds, generate_window, read_jsonl
from canovatwin.learning.model import SIGNATURE_CLASSES, SIGNATURE_FAULTS, SignatureScore
from canovatwin.learning.site import SiteLabel, SiteLabelSet, build_site_rows, main
from canovatwin.policy import Policy
from canovatwin.state import AnalysisContext
from canovatwin.supervisor import Supervisor
from canovatwin.telemetry import Scenario


def fresh_spec() -> DatasetSpec:
    # Seeds far from every training, validation, test and evaluation range.
    return DatasetSpec(
        dataset_id="guard",
        seeds={
            "train": SplitSeeds(first=90_000_000, count=1),
            "validation": SplitSeeds(first=91_000_000, count=1),
            "test": SplitSeeds(first=92_000_000, count=400),
        },
    )


def test_signal_analyzer_publishes_signature_probabilities(request_factory):
    run = Supervisor().run(request_factory(Scenario.COOLING_LOSS))
    metrics = {e.metric: e for e in run.evidence if e.producer == "A03"}
    probabilities = [metrics[f"signature_p_{name}"].value for name in SIGNATURE_CLASSES]
    assert sum(probabilities) == pytest.approx(1.0)
    assert metrics["signature_max_abs_z"].unit == "z"
    top = run.report.hypotheses[0]
    assert top.fault_code == FaultCode.COOLING_LOSS and top.assessment == "candidate"
    assert metrics["signature_p_cooling_loss"].evidence_id in top.supporting_evidence
    assert re.search(r"model olasılığı (> %99|%\d{1,2},\d); simülasyon", top.explanation)
    assert "%100" not in top.explanation
    assert any("imza sınıflandırıcısından" in text for text in run.report.limitations)


def test_verifier_rejects_altered_signature_evidence(request_factory):
    request = request_factory(Scenario.FAN_LOSS)
    ctx = AnalysisContext("INC-0123456789abcdef", request, Policy())
    quality = check_quality(ctx)
    ctx = replace(ctx, quality=quality, evidence=quality.evidence)
    signals = analyze_signals(ctx)
    forged = tuple(
        e.model_copy(update={"value": 0.99}) if e.metric == "signature_p_normal" else e
        for e in signals.evidence
    )
    ctx = replace(ctx, signals=SignalResult(evidence=forged), evidence=ctx.evidence + forged)
    result = verify(ctx)
    assert not result.passed
    assert "Signal statistics disagree with source telemetry" in result.errors


def test_out_of_distribution_windows_fall_back_to_rules(request_factory, monkeypatch):
    def far(features, model=None):
        probabilities = dict.fromkeys(SIGNATURE_CLASSES, 0.0) | {"normal": 1.0}
        return SignatureScore(probabilities=probabilities, max_abs_z=1e6, ood_z_limit=25.0)

    monkeypatch.setattr(signature_module, "score_features", far)
    run = Supervisor().run(request_factory(Scenario.COOLING_LOSS))
    assert run.status == "completed"
    assert "FAULT_SIGNATURE" not in {o.code for o in run.report.observations}
    assert FaultCode.COOLING_LOSS in {h.fault_code for h in run.report.hypotheses}
    assert all("olasılık" not in h.explanation for h in run.report.hypotheses)
    assert any("eğitim aralığının dışında" in text for text in run.report.limitations)


def test_short_windows_skip_the_classifier_and_still_complete(request_factory):
    request = request_factory(Scenario.COOLING_LOSS)
    short = request.window.model_copy(update={"samples": request.window.samples[-8:]})
    run = Supervisor().run(request.model_copy(update={"window": short, "as_of": short.samples[-1].timestamp}))
    assert run.status == "completed"
    assert not any(e.metric.startswith("signature_") for e in run.evidence)


def test_fresh_twin_windows_are_diagnosed_accurately():
    """Regression guard on windows no training or tuning step has seen."""
    spec = fresh_spec()
    hits = scored = alarms = faults = 0
    for seed in range(92_000_000, 92_000_000 + 180):
        scenario, case, _ = generate_window(spec, seed)
        run = Supervisor().run(AnalysisRequest(window=case.window, as_of=case.observation_time))
        assert run.status == "completed"
        if run.report.status == "insufficient_data":
            continue
        truth = set(SIGNATURE_FAULTS[scenario.value])
        if truth:
            faults += 1
            alarms += run.report.status == "needs_review"
        predicted = [h.fault_code for h in run.report.hypotheses]
        scored += 1
        hits += set(predicted[: len(truth)]) == truth if truth else not predicted
    assert scored >= 170
    assert alarms / faults >= 0.97
    assert hits / scored >= 0.85


# --- site retraining path -------------------------------------------------------------


def site_dataset(
    tmp_path, scenarios=(Scenario.FAN_LOSS, Scenario.COOLING_LOSS, Scenario.NORMAL), *, blank_train=False
):
    channels = {
        name: Channel(
            column=name,
            unit="degC"
            if name.endswith("_c")
            else "pct"
            if name.endswith("_pct")
            else "m3/s"
            if name == "airflow_m3s"
            else "kW",
        )
        for name in CHANNEL_UNITS
    }
    spec = fresh_spec()
    parts = []
    for index, (split, scenario) in enumerate(zip(("train", "validation", "test"), scenarios, strict=True)):
        seed = 93_000_000 + index * 1000
        while generate_window(spec, seed)[0] != scenario:
            seed += 1
        _, case, _ = generate_window(spec, seed)
        start = datetime(2026, 3, 1, tzinfo=UTC) + timedelta(days=index)
        rows = ["timestamp," + ",".join(channels)]
        for offset, sample in enumerate(case.window.samples):
            stamp = (start + timedelta(seconds=offset)).isoformat()
            rows.append(
                stamp
                + ","
                + ",".join(
                    ""
                    if getattr(sample, n) is None
                    or (blank_train and split == "train" and n == "inlet_c" and offset > 10)
                    else repr(getattr(sample, n))
                    for n in channels
                )
            )
        content = ("\n".join(rows) + "\n").encode()
        (tmp_path / f"{split}.csv").write_bytes(content)
        parts.append(
            Partition(
                partition_id=f"site-{split}",
                split=split,
                asset_id=f"crac-{index}",
                path=f"{split}.csv",
                sha256=hashlib.sha256(content).hexdigest(),
            )
        )
    manifest = DatasetManifest(
        dataset_id="site-pilot",
        source_url="https://example.org/site-pilot",
        license_identifier="proprietary",
        license_note="Internal pilot telemetry; do not publish.",
        timestamp_column="timestamp",
        expected_interval_s=1.0,
        channels=channels,
        partitions=tuple(parts),
    )
    labels = SiteLabelSet(
        dataset_id="site-pilot",
        labels=tuple(
            SiteLabel(
                partition_id=f"site-{split}",
                offset=0,
                count=60,
                label=scenario.value,
                labelled_by="maintenance-team",
                reference=f"WO-{index}",
            )
            for index, (split, scenario) in enumerate(
                zip(("train", "validation", "test"), scenarios, strict=True)
            )
        ),
    )
    return manifest, labels


def test_site_rows_inherit_partition_splits_and_record_provenance(tmp_path):
    manifest, labels = site_dataset(tmp_path)
    rows, rejected = build_site_rows(
        manifest, tmp_path, labels, nominal_airflow_m3s=2.5, nominal_cooling_kw=10.0
    )
    assert not rejected
    assert [(r.split, r.label, r.source) for r in rows] == [
        ("train", "fan_loss", "site"),
        ("validation", "cooling_loss", "site"),
        ("test", "normal", "site"),
    ]
    assert rows[0].context["labelled_by"] == "maintenance-team"
    assert rows[0].context["file_sha256"] == manifest.partitions[0].sha256


def test_site_rows_reject_unusable_windows_and_foreign_labels(tmp_path):
    manifest, labels = site_dataset(tmp_path, scenarios=(Scenario.NORMAL,) * 3, blank_train=True)
    rows, rejected = build_site_rows(
        manifest, tmp_path, labels, nominal_airflow_m3s=2.5, nominal_cooling_kw=10.0
    )
    assert [item.partition_id for item in rejected] == ["site-train"]
    assert "QUALITY_MISSING_VALUES" in rejected[0].reason
    assert len(rows) == 2
    with pytest.raises(ValueError, match="different dataset"):
        build_site_rows(
            manifest,
            tmp_path,
            labels.model_copy(update={"dataset_id": "other"}),
            nominal_airflow_m3s=2.5,
            nominal_cooling_kw=10.0,
        )
    with pytest.raises(ValidationError):
        SiteLabelSet(dataset_id="x", labels=(labels.labels[0], labels.labels[0]))


def test_site_rows_cli_writes_a_trainable_file(tmp_path, capsys):
    manifest, labels = site_dataset(tmp_path)
    (tmp_path / "manifest.json").write_text(manifest.model_dump_json())
    (tmp_path / "labels.json").write_text(labels.model_dump_json())
    out = tmp_path / "rows.jsonl"
    code = main(
        [
            str(tmp_path / "manifest.json"),
            str(tmp_path / "labels.json"),
            "--output",
            str(out),
            "--nominal-airflow",
            "2.5",
            "--nominal-cooling",
            "10",
        ]
    )
    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["accepted"] == {"train": 1, "validation": 1, "test": 1}
    assert [row.source for row in read_jsonl(out)] == ["site"] * 3
