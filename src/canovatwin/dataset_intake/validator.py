"""Bounded CSV validation, unit normalization and split leakage checks.

The same row checks serve the offline dataset command (English messages) and the
panel's CSV upload (Turkish messages): every rejection carries both.
"""

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from datetime import datetime
from math import isfinite
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from ..analysis.quality import BOUNDS
from ..coverage import CHANNEL_LABELS
from .models import (
    Channel,
    DatasetManifest,
    IntakeError,
    IntakeReport,
    Partition,
    PartitionSummary,
    check_mapping,
)

__all__ = ["IntakeError", "ParsedCSV", "check_mapping", "parse_csv", "validate_dataset"]

MAX_BYTES = 10_000_000
MAX_ROWS = 100_000


@dataclass
class ParsedCSV:
    """Normalized rows of one CSV, in canonical channel names and units."""

    timestamps: list[datetime] = field(default_factory=list)
    rows: list[dict[str, float | None]] = field(default_factory=list)
    gaps: list[float] = field(default_factory=list)
    missing: dict[str, int] = field(default_factory=dict)
    invalid: dict[str, int] = field(default_factory=dict)
    content_fingerprint: str = ""


def _convert(value: float, unit: str) -> float:
    if unit == "degF":
        return (value - 32) * 5 / 9
    if unit == "K":
        return value - 273.15
    if unit == "fraction":
        return value * 100
    if unit == "m3/h":
        return value / 3600
    if unit == "W":
        return value / 1000
    return value


def _timestamp(value: str, partition_id: str, row: int, zone: ZoneInfo | None = None) -> datetime:
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise IntakeError(
            f"{partition_id} row {row}: invalid ISO 8601 timestamp",
            f"{row}. satırdaki zaman damgası ISO 8601 biçiminde değil (örnek: 2026-01-01T08:00:00+03:00).",
        ) from None
    if result.utcoffset() is None:
        if zone is not None:
            # A wall-clock time read in the site's zone; one that carries an offset keeps it.
            return result.replace(tzinfo=zone)
        raise IntakeError(
            f"{partition_id} row {row}: timestamp needs a UTC offset",
            f"{row}. satırdaki zaman damgasında saat dilimi yok; sonuna +03:00 veya Z ekleyin ya da "
            "yüklerken saat dilimini seçin.",
        )
    return result


def _number(raw: str, decimal: str) -> float:
    """A cell as a float. With a decimal comma, "22,5" is 22.5; a dot is then refused, so a
    thousands separator ("1.234,5") cannot silently change a value."""
    if decimal == ",":
        if "." in raw:
            raise ValueError(raw)
        raw = raw.replace(",", ".")
    return float(raw)


def parse_csv(
    data: bytes,
    timestamp_column: str,
    channels: dict[str, Channel],
    label: str = "upload",
    *,
    delimiter: str = ",",
    decimal: str = ".",
    zone: ZoneInfo | None = None,
) -> ParsedCSV:
    """Check and normalize every row: header, column count, ISO 8601 time with an offset,
    strictly increasing time, numeric and finite values, unit conversion.

    Out-of-range values are counted, not rejected: the analysis quality gate reports them.
    The dataset command keeps the defaults (comma, decimal point, offsets required); the
    panel upload may choose a semicolon, a decimal comma and a zone for offset-less times.
    """
    if delimiter not in (",", ";") or decimal not in (".", ",") or delimiter == decimal:
        raise IntakeError(
            "Unsupported delimiter and decimal separator",
            "Sütun ayırıcı virgül veya noktalı virgül olmalı; ondalık virgül yalnız noktalı virgülle "
            "ayrılmış dosyada kullanılabilir.",
        )
    parsed = ParsedCSV(missing=dict.fromkeys(channels, 0), invalid=dict.fromkeys(channels, 0))
    content_hash = hashlib.sha256()
    try:
        reader = csv.DictReader(
            io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=delimiter, strict=True
        )
        header = reader.fieldnames
        if delimiter == "," and header is not None and len(header) == 1 and ";" in header[0]:
            raise IntakeError(
                "CSV columns look semicolon-separated",
                "Sütunlar noktalı virgülle ayrılmış görünüyor; sütun ayırıcı olarak noktalı virgülü seçin.",
            )
        if header is None or len(header) != len(set(header)):
            raise IntakeError(
                "CSV header is missing or repeated",
                "CSV'nin ilk satırı sütun adlarını içermeli ve her ad bir kez geçmeli.",
            )
        needed = [timestamp_column, *(channel.column for channel in channels.values())]
        absent = [column for column in needed if column not in header]
        if absent:
            raise IntakeError(
                "CSV is missing a mapped column", f"Eşlenen sütun CSV'de yok: {', '.join(absent)}."
            )
        for row_number, record in enumerate(reader, start=2):
            if row_number > MAX_ROWS + 1:
                raise IntakeError(
                    f"CSV exceeds {MAX_ROWS} data rows",
                    f"CSV en fazla {MAX_ROWS:,} veri satırı içerebilir.".replace(",", "."),
                )
            if None in record or any(value is None for value in record.values()):
                raise IntakeError(
                    f"row {row_number}: inconsistent CSV column count",
                    f"{row_number}. satırdaki sütun sayısı başlık satırıyla aynı değil.",
                )
            current = _timestamp(record[timestamp_column], label, row_number, zone)
            if parsed.timestamps:
                gap = (current - parsed.timestamps[-1]).total_seconds()
                if gap <= 0:
                    raise IntakeError(
                        f"{label} row {row_number}: timestamps are not increasing",
                        f"{row_number}. satırın zamanı bir öncekinden ileri değil; satırlar zamana göre "
                        "artan sırada olmalı ve aynı zaman tekrar etmemeli.",
                    )
                parsed.gaps.append(gap)
            parsed.timestamps.append(current)
            normalized_row: dict[str, float | None] = {}
            for name, channel in channels.items():
                raw = record[channel.column].strip()
                if not raw:
                    parsed.missing[name] += 1
                    normalized_row[name] = None
                    continue
                try:
                    value = _number(raw, decimal)
                except ValueError:
                    example = (
                        "virgül, örnek 22,5; binlik ayırıcı kullanmayın"
                        if decimal == ","
                        else "nokta, örnek 22.5"
                    )
                    raise IntakeError(
                        f"{label} row {row_number}: nonnumeric {name}",
                        f"{row_number}. satırdaki {CHANNEL_LABELS[name]} değeri sayı değil "
                        f"(ondalık ayırıcı {example}).",
                    ) from None
                if not isfinite(value):
                    raise IntakeError(
                        f"{label} row {row_number}: nonfinite {name}",
                        f"{row_number}. satırdaki {CHANNEL_LABELS[name]} değeri sonlu bir sayı değil.",
                    )
                normalized = _convert(value, channel.unit)
                normalized_row[name] = round(normalized, 6) if normalized else 0.0
                low, high = BOUNDS[name]
                parsed.invalid[name] += not low <= normalized <= high
            parsed.rows.append(normalized_row)
            content_hash.update(
                json.dumps(normalized_row, sort_keys=True, separators=(",", ":")).encode() + b"\n"
            )
    except (UnicodeError, csv.Error) as exc:
        raise IntakeError(
            f"{label}: invalid UTF-8 or CSV: {exc}",
            "Dosya UTF-8 kodlu ve seçilen ayırıcıyla ayrılmış geçerli bir CSV değil.",
        ) from None
    if len(parsed.timestamps) < 3:
        raise IntakeError(f"{label}: at least three rows are required", "CSV en az 3 veri satırı içermeli.")
    parsed.content_fingerprint = content_hash.hexdigest()
    return parsed


def _read_partition(root: Path, manifest: DatasetManifest, part: Partition) -> PartitionSummary:
    path = (root / part.path).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"{part.partition_id}: CSV path escapes the manifest directory or is missing")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"{part.partition_id}: CSV exceeds 10 MB")
    actual_hash = hashlib.sha256(data).hexdigest()
    if actual_hash != part.sha256:
        raise ValueError(f"{part.partition_id}: CSV SHA-256 mismatch")
    parsed = parse_csv(data, manifest.timestamp_column, manifest.channels, part.partition_id)
    return PartitionSummary(
        partition_id=part.partition_id,
        split=part.split,
        asset_id=part.asset_id,
        sha256=actual_hash,
        content_fingerprint=parsed.content_fingerprint,
        rows=len(parsed.timestamps),
        first=parsed.timestamps[0],
        last=parsed.timestamps[-1],
        median_interval_s=median(parsed.gaps),
        max_gap_s=max(parsed.gaps),
        missing_by_channel=parsed.missing,
        out_of_range_by_channel=parsed.invalid,
        gap_count=sum(gap > manifest.expected_interval_s * 1.5 for gap in parsed.gaps),
    )


def validate_dataset(manifest: DatasetManifest, root: Path) -> IntakeReport:
    manifest = DatasetManifest.model_validate(manifest.model_dump())
    summaries = tuple(_read_partition(root, manifest, part) for part in manifest.partitions)
    fingerprints: dict[str, str] = {}
    for part in summaries:
        prior_split = fingerprints.get(part.content_fingerprint)
        if prior_split is not None and prior_split != part.split:
            raise ValueError("Identical normalized telemetry content occurs in multiple evaluation splits")
        fingerprints[part.content_fingerprint] = part.split
    for index, left in enumerate(summaries):
        for right in summaries[index + 1 :]:
            if left.asset_id != right.asset_id or left.split == right.split:
                continue
            if manifest.isolation == "asset":
                raise ValueError(f"Asset {left.asset_id} occurs in multiple evaluation splits")
            separated = (right.first - left.last).total_seconds() > manifest.embargo_s or (
                left.first - right.last
            ).total_seconds() > manifest.embargo_s
            if not separated:
                raise ValueError(f"Asset {left.asset_id} has overlapping or unembargoed split intervals")
    digest = hashlib.sha256(
        json.dumps(manifest.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return IntakeReport(
        dataset_id=manifest.dataset_id,
        manifest_sha256=digest,
        source_url=manifest.source_url,
        license_identifier=manifest.license_identifier,
        license_note=manifest.license_note,
        isolation=manifest.isolation,
        embargo_s=manifest.embargo_s,
        partitions=summaries,
    )
