"""Labelled site windows for retraining once real sensors are connected.

    canovatwin-site-rows manifest.json labels.json --output .local/site-rows.jsonl \\
        --nominal-airflow 2.5 --nominal-cooling 10

The CSV goes through the existing intake contract first (checksums, units, timestamps and
asset/time-isolated splits), so a site window inherits its split from its partition and can
never leak across train/validation/test. Labels are engineering judgements, for example from
maintenance tickets; each one records who assigned it. A window the runtime quality gate would
refuse, or one missing a channel the features need, is rejected with its reason instead of
being silently dropped.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from ..analysis.quality import check_quality
from ..contracts import AnalysisRequest, Contract
from ..dataset_intake.models import DatasetManifest
from ..dataset_intake.review import load_window, review_policy
from ..dataset_intake.validator import validate_dataset
from ..state import AnalysisContext
from .dataset import DatasetRow, write_jsonl
from .features import extract_features, supports
from .model import SignatureClass


class SiteLabel(Contract):
    partition_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    offset: int = Field(ge=0)
    count: int = Field(ge=9, le=600)
    label: SignatureClass
    labelled_by: str = Field(min_length=1, max_length=100)
    reference: str = Field(default="", max_length=300, description="Ticket, work order or log reference")


class SiteLabelSet(Contract):
    schema_version: Literal["1.0"] = "1.0"
    dataset_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    labels: tuple[SiteLabel, ...] = Field(min_length=1, max_length=100_000)

    @model_validator(mode="after")
    def no_overlapping_windows(self):
        spans: dict[str, list[tuple[int, int]]] = {}
        for item in self.labels:
            spans.setdefault(item.partition_id, []).append((item.offset, item.offset + item.count))
        for windows in spans.values():
            windows.sort()
            if any(a[1] > b[0] for a, b in zip(windows, windows[1:], strict=False)):
                raise ValueError("Labelled windows in one partition must not overlap")
        return self


class RejectedWindow(Contract):
    partition_id: str
    offset: int
    reason: str


def build_site_rows(
    manifest: DatasetManifest,
    root: Path,
    labels: SiteLabelSet,
    *,
    nominal_airflow_m3s: float,
    nominal_cooling_kw: float,
) -> tuple[list[DatasetRow], list[RejectedWindow]]:
    if labels.dataset_id != manifest.dataset_id:
        raise ValueError("Labels belong to a different dataset")
    if nominal_airflow_m3s <= 0 or nominal_cooling_kw <= 0:
        raise ValueError("Nominal ratings must be positive")
    intake = validate_dataset(manifest, root)
    rows, rejected = [], []
    for index, item in enumerate(labels.labels):
        _, _, part, window = load_window(
            manifest, root, item.partition_id, offset=item.offset, count=item.count, validated=intake
        )
        policy = review_policy(manifest, window).model_copy(
            update={"nominal_airflow_m3s": nominal_airflow_m3s, "nominal_cooling_kw": nominal_cooling_kw}
        )
        request = AnalysisRequest(window=window, as_of=window.samples[-1].timestamp)
        quality = check_quality(AnalysisContext("INC-site-label", request, policy))
        if not quality.usable:
            codes = ", ".join(issue.code for issue in quality.issues)
            rejected.append(RejectedWindow(partition_id=part.partition_id, offset=item.offset, reason=codes))
            continue
        if not supports(window.samples):
            rejected.append(
                RejectedWindow(
                    partition_id=part.partition_id,
                    offset=item.offset,
                    reason="Signature features need all temperature, fan, airflow, load and cooling channels",
                )
            )
            continue
        features = extract_features(
            window.samples, nominal_airflow_m3s=nominal_airflow_m3s, nominal_cooling_kw=nominal_cooling_kw
        )
        rows.append(
            DatasetRow(
                split=part.split,
                seed=index,
                label=item.label,
                features=features,
                source="site",
                context={
                    "dataset_id": manifest.dataset_id,
                    "partition_id": part.partition_id,
                    "asset_id": part.asset_id,
                    "file_sha256": part.sha256,
                    "offset": item.offset,
                    "count": item.count,
                    "labelled_by": item.labelled_by,
                    "reference": item.reference,
                },
            )
        )
    return rows, rejected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="canovatwin-site-rows", description=__doc__.splitlines()[0])
    parser.add_argument("manifest", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--nominal-airflow", type=float, required=True, help="Rated airflow, m3/s")
    parser.add_argument("--nominal-cooling", type=float, required=True, help="Rated cooling capacity, kW")
    args = parser.parse_args(argv)
    manifest = DatasetManifest.model_validate_json(args.manifest.read_text(encoding="utf-8"))
    labels = SiteLabelSet.model_validate_json(args.labels.read_text(encoding="utf-8"))
    rows, rejected = build_site_rows(
        manifest,
        args.manifest.resolve().parent,
        labels,
        nominal_airflow_m3s=args.nominal_airflow,
        nominal_cooling_kw=args.nominal_cooling,
    )
    write_jsonl(rows, args.output)
    summary = {
        "dataset_id": manifest.dataset_id,
        "labels_sha256": hashlib.sha256(args.labels.read_bytes()).hexdigest(),
        "accepted": {split: sum(r.split == split for r in rows) for split in ("train", "validation", "test")},
        "rejected": [item.model_dump() for item in rejected],
    }
    print(json.dumps(summary, indent=2))
    if rejected:
        print(f"{len(rejected)} labelled window(s) rejected; see 'rejected'.", file=sys.stderr)
    return 0 if rows else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
