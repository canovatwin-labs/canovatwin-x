"""Build an exploratory, read-only review from a fully checked CSV partition."""

import csv
import hashlib
import io
from pathlib import Path

from ..contracts import AnalysisRequest, SensorSample, TelemetryWindow
from ..policy import Policy
from ..supervisor import Supervisor
from .models import CHANNEL_UNITS, DatasetManifest, ExternalReviewReport, IntakeReport, Partition
from .validator import MAX_BYTES, _convert, _timestamp, validate_dataset


def load_window(
    manifest: DatasetManifest,
    root: Path,
    partition_id: str,
    *,
    offset: int = 0,
    count: int = 120,
    validated: IntakeReport | None = None,
) -> tuple[DatasetManifest, IntakeReport, Partition, TelemetryWindow]:
    """Validate the whole dataset (unless an intake report for it is passed), then read one window.

    The partition's SHA-256 is re-checked on every read, so a reused intake report cannot
    hide a file that changed after validation.
    """
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("offset must be a nonnegative integer")
    if isinstance(count, bool) or not isinstance(count, int) or not 3 <= count <= 600:
        raise ValueError("count must be an integer between 3 and 600")
    manifest = DatasetManifest.model_validate(manifest.model_dump())
    intake = validated or validate_dataset(manifest, root)
    part = next((part for part in manifest.partitions if part.partition_id == partition_id), None)
    if part is None:
        raise ValueError("Unknown partition ID")
    path = (root / part.path).resolve()
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if hashlib.sha256(data).hexdigest() != part.sha256:
        raise ValueError("CSV changed after validation")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    selected = []
    for index, row in enumerate(reader):
        if index < offset:
            continue
        if len(selected) == count:
            break
        values = {field: None for field in CHANNEL_UNITS}
        for name, channel in manifest.channels.items():
            raw = row[channel.column].strip()
            values[name] = _convert(float(raw), channel.unit) if raw else None
        selected.append(
            SensorSample(
                sample_id=f"{partition_id}-{index:06d}",
                timestamp=_timestamp(row[manifest.timestamp_column], partition_id, index + 2),
                **values,
            )
        )
    if len(selected) != count:
        raise ValueError("Requested review window exceeds the CSV partition")
    window = TelemetryWindow(
        source="declared_external",
        asset_id=part.asset_id,
        samples=tuple(selected),
        unmeasured=tuple(name for name in CHANNEL_UNITS if name not in manifest.channels),
    )
    return manifest, intake, part, window


def review_policy(manifest: DatasetManifest, window: TelemetryWindow) -> Policy:
    span_s = (window.samples[-1].timestamp - window.samples[0].timestamp).total_seconds()
    return Policy(
        max_gap_s=max(5.0, manifest.expected_interval_s * 1.5),
        max_window_s=max(3600.0, span_s + 1),
    )


def review_partition(
    manifest: DatasetManifest, root: Path, partition_id: str, *, offset: int = 0, count: int = 120
) -> ExternalReviewReport:
    manifest, intake, part, window = load_window(manifest, root, partition_id, offset=offset, count=count)
    selected = window.samples
    request = AnalysisRequest(window=window, as_of=selected[-1].timestamp)
    run = Supervisor(review_policy(manifest, window)).run(request)
    return ExternalReviewReport(
        dataset_id=manifest.dataset_id,
        manifest_sha256=intake.manifest_sha256,
        partition_id=part.partition_id,
        asset_id=part.asset_id,
        file_sha256=part.sha256,
        source_url=manifest.source_url,
        license_identifier=manifest.license_identifier,
        license_note=manifest.license_note,
        offset=offset,
        count=count,
        input_sha256=hashlib.sha256(request.model_dump_json().encode()).hexdigest(),
        run=run,
    )
