"""canovatwin-train: build a twin dataset, train the signature classifier and report.

    canovatwin-train examples/training/twin-dataset-v1.json --output-dir .local/training/run-001
    canovatwin-train SPEC --output-dir DIR --site-rows site.jsonl   # add labelled site windows
    canovatwin-train SPEC --output-dir DIR --install                 # replace the packaged model

Outputs never overwrite an existing folder. --install rewrites the packaged artifact and its
pinned digest; review the diff and bump ENGINE_VERSION in the same change.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from time import perf_counter

from ..version import ENGINE_VERSION
from .dataset import SPLITS, DatasetSpec, iter_rows, read_jsonl, write_jsonl
from .features import FEATURE_VERSION
from .model import ARTIFACT_NAME, canonical_bytes
from .training import TrainingConfig, train

_PACKAGE = Path(__file__).resolve().parent


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.2f}%"


def render_markdown(report: dict, digest: str) -> str:
    lines = [
        f"# Fault-signature classifier — {report['model_id']}",
        "",
        f"Artifact SHA-256: `{digest}` · features: `{FEATURE_VERSION}`",
        f"Selected: {report['selection']['hidden_units']} hidden units, L2={report['selection']['l2']}, "
        f"epoch {report['selection']['best_epoch']} (validation log-loss "
        f"{report['selection']['validation_log_loss']:.4f}).",
        f"Decision thresholds (validation only): {report['decision']}",
        "",
        "Windows are digital-twin data with measurement augmentation. Thresholds and model",
        "selection never saw the test split.",
        "",
        "| Split | Windows | Top-1 | Top-2 | Macro F1 (fault set) | Exact fault set | Alarm recall | False alarms | ECE |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for split in SPLITS:
        c = report["splits"][split]["classification"]
        d = report["splits"][split]["diagnosis"]
        lines.append(
            f"| {split} | {c['windows']} | {_pct(c['top1_accuracy'])} | {_pct(c['top2_accuracy'])} | "
            f"{_pct(d['macro_f1'])} | {_pct(d['exact_set_accuracy'])} | {_pct(d['alarm']['recall'])} | "
            f"{_pct(d['alarm']['false_alarm_rate'])} | {c['expected_calibration_error']:.4f} |"
        )
    for split, values in report.get("site", {}).items():
        c, d = values["classification"], values["diagnosis"]
        lines.append(
            f"| site/{split} | {c['windows']} | {_pct(c['top1_accuracy'])} | {_pct(c['top2_accuracy'])} | "
            f"{_pct(d['macro_f1'])} | {_pct(d['exact_set_accuracy'])} | {_pct(d['alarm']['recall'])} | "
            f"{_pct(d['alarm']['false_alarm_rate'])} | {c['expected_calibration_error']:.4f} |"
        )
    test = report["splits"]["test"]["classification"]
    lines += [
        "",
        "## Test split per class",
        "",
        "| Class | Support | Precision | Recall |",
        "|---|---|---|---|",
    ]
    for name, item in test["per_class"].items():
        lines.append(f"| {name} | {item['support']} | {_pct(item['precision'])} | {_pct(item['recall'])} |")
    names = list(test["confusion"])
    lines += ["", "## Test confusion (rows: truth, columns: top-1)", "", "| | " + " | ".join(names) + " |"]
    lines.append("|---" * (len(names) + 1) + "|")
    for truth in names:
        lines.append(f"| {truth} | " + " | ".join(str(test["confusion"][truth][p]) for p in names) + " |")
    return "\n".join(lines) + "\n"


def install(artifact: bytes, digest: str) -> None:
    (_PACKAGE / "models" / ARTIFACT_NAME).write_bytes(artifact)
    source = _PACKAGE / "model.py"
    text = source.read_text(encoding="utf-8")
    updated, count = re.subn(r'ARTIFACT_SHA256 = "[0-9a-f]{64}"', f'ARTIFACT_SHA256 = "{digest}"', text)
    if count != 1:
        raise RuntimeError("Could not update the pinned artifact digest")
    source.write_text(updated, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="canovatwin-train", description=__doc__.splitlines()[0])
    parser.add_argument("spec", type=Path, help="Dataset specification JSON")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--site-rows", type=Path, help="Labelled site windows from canovatwin-site-rows")
    parser.add_argument("--model-id", default="fault-signature-v1")
    parser.add_argument("--install", action="store_true", help="Replace the packaged model artifact")
    parser.add_argument(
        "--min-site-test-macro-f1",
        type=float,
        help="Refuse --install unless labelled site test windows reach this fault-set macro F1 (0..1)",
    )
    args = parser.parse_args(argv)
    if args.output_dir.exists():
        parser.error(f"{args.output_dir} already exists; choose a new folder")
    spec = DatasetSpec.model_validate_json(args.spec.read_text(encoding="utf-8"))
    started = perf_counter()
    rows = [row for split in SPLITS for row in iter_rows(spec, split)]
    synthetic = len(rows)
    if args.site_rows:
        rows += read_jsonl(args.site_rows)
    print(
        f"Dataset: {synthetic} twin windows, {len(rows) - synthetic} site windows "
        f"({perf_counter() - started:.1f}s)",
        file=sys.stderr,
    )
    provenance = {
        "dataset_spec": spec.model_dump(mode="json"),
        "dataset_spec_sha256": hashlib.sha256(canonical_bytes(spec.model_dump(mode="json"))).hexdigest(),
        "engine_version_at_training": ENGINE_VERSION,
        "windows": {split: sum(row.split == split for row in rows) for split in SPLITS},
        "site_windows": len(rows) - synthetic,
    }
    model, report = train(rows, model_id=args.model_id, provenance=provenance, config=TrainingConfig())
    artifact = canonical_bytes(model.model_dump(mode="json"))
    digest = hashlib.sha256(artifact).hexdigest()
    args.output_dir.mkdir(parents=True)
    write_jsonl(rows, args.output_dir / "dataset.jsonl")
    (args.output_dir / ARTIFACT_NAME).write_bytes(artifact)
    (args.output_dir / "report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (args.output_dir / "report.md").write_text(render_markdown(report, digest), encoding="utf-8")
    test = report["splits"]["test"]
    print(
        f"Test: top-1 {_pct(test['classification']['top1_accuracy'])}, "
        f"top-2 {_pct(test['classification']['top2_accuracy'])}, "
        f"fault-set macro F1 {_pct(test['diagnosis']['macro_f1'])}; artifact {digest}"
    )
    site_test = report.get("site", {}).get("test")
    if site_test:
        print(
            f"Site test ({site_test['classification']['windows']} windows): "
            f"top-1 {_pct(site_test['classification']['top1_accuracy'])}, "
            f"fault-set macro F1 {_pct(site_test['diagnosis']['macro_f1'])}"
        )
    if args.install and args.min_site_test_macro_f1 is not None:
        achieved = (site_test or {}).get("diagnosis", {}).get("macro_f1")
        if achieved is None or achieved < args.min_site_test_macro_f1:
            print(
                "Not installed: labelled site test windows did not reach the required macro F1.",
                file=sys.stderr,
            )
            return 2
    if args.install:
        install(artifact, digest)
        print("Installed. Bump ENGINE_VERSION and review the diff before committing.", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
