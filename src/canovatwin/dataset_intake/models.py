"""Strict intake contracts; declared provenance is never treated as verified."""

from datetime import datetime
from pathlib import PurePath
from typing import Literal

from pydantic import Field, model_validator

from ..contracts import AnalysisRun, Contract
from ..coverage import CHANNEL_LABELS, ChannelCoverage

Split = Literal["train", "validation", "test"]
Isolation = Literal["asset", "time"]
CHANNEL_UNITS: dict[str, tuple[str, ...]] = {
    **{
        name: ("degC", "degF", "K")
        for name in ("inlet_c", "reference_inlet_c", "return_c", "supply_c", "ambient_c")
    },
    **{name: ("pct", "fraction") for name in ("humidity_pct", "fan_command_pct", "fan_feedback_pct")},
    "airflow_m3s": ("m3/s", "m3/h"),
    "it_load_kw": ("kW", "W"),
    "cooling_kw": ("kW", "W"),
}


class Channel(Contract):
    column: str = Field(min_length=1, max_length=100)
    unit: str = Field(min_length=1, max_length=16)


class UploadMetadata(Contract):
    """What a panel upload was: the analysis keeps only its window, the record keeps this.

    Saved with the run so the incident list can name the file and the report can say how
    much of it was analysed. The file name is the browser's, never a path on this machine.
    """

    file_name: str | None = Field(default=None, pattern=r"^[^\x00-\x1f\x7f/\\]{1,200}$")
    total_rows: int = Field(ge=3, le=100_000)
    analyzed_rows: int = Field(ge=3, le=600)
    delimiter: Literal[",", ";"] = ","
    decimal: Literal[".", ","] = "."
    timezone: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def coherent(self):
        if self.analyzed_rows > self.total_rows:
            raise ValueError("Cannot analyse more rows than the file holds")
        return self


class IntakeError(ValueError):
    """A rejected CSV. ``str()`` is the English text; ``turkish`` is shown in the panel."""

    def __init__(self, message: str, turkish: str):
        super().__init__(message)
        self.turkish = turkish


def check_mapping(timestamp_column: str, channels: dict[str, Channel]) -> None:
    """One CSV column per canonical channel, in a supported unit."""
    if not channels:
        raise IntakeError(
            "At least one channel must be mapped", "En az bir kanalı bir CSV sütunuyla eşleyin."
        )
    unknown = set(channels) - set(CHANNEL_UNITS)
    if unknown:
        raise IntakeError("Unknown canonical channel", f"Bilinmeyen kanal: {', '.join(sorted(unknown))}.")
    columns = [channel.column for channel in channels.values()]
    if len(set(columns + [timestamp_column])) != len(columns) + 1:
        raise IntakeError(
            "CSV columns must map to exactly one canonical field",
            "Her CSV sütunu yalnız bir kanala (veya zaman damgasına) eşlenebilir.",
        )
    for name, channel in channels.items():
        if channel.unit not in CHANNEL_UNITS[name]:
            raise IntakeError(
                f"Unsupported unit for {name}: {channel.unit}",
                f"{CHANNEL_LABELS[name][0].upper()}{CHANNEL_LABELS[name][1:]} için birim desteklenmiyor: "
                f"{channel.unit} "
                f"(desteklenen: {', '.join(CHANNEL_UNITS[name])}).",
            )


class Partition(Contract):
    partition_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    split: Split
    asset_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    path: str = Field(min_length=1, max_length=200)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def safe_path(self):
        location = PurePath(self.path)
        if location.is_absolute() or ".." in location.parts or location.suffix.lower() != ".csv":
            raise ValueError("Partition path must be a relative CSV path without parent traversal")
        return self


class DatasetManifest(Contract):
    schema_version: Literal["1.0"] = "1.0"
    dataset_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    source_url: str = Field(pattern=r"^https://[^\s]{1,500}$")
    license_identifier: str = Field(pattern=r"^[A-Za-z0-9.+-]{1,80}$")
    license_note: str = Field(min_length=10, max_length=1000)
    isolation: Isolation = "asset"
    embargo_s: int = Field(default=3600, ge=0, le=604800)
    timestamp_column: str = Field(min_length=1, max_length=100)
    expected_interval_s: float = Field(gt=0, le=3600)
    channels: dict[str, Channel] = Field(min_length=1, max_length=11)
    partitions: tuple[Partition, ...] = Field(min_length=3, max_length=100)

    @model_validator(mode="after")
    def consistent_mapping(self):
        check_mapping(self.timestamp_column, self.channels)
        if {part.split for part in self.partitions} != {"train", "validation", "test"}:
            raise ValueError("All three evaluation splits are required")
        if len({part.partition_id for part in self.partitions}) != len(self.partitions):
            raise ValueError("Partition IDs must be unique")
        if len({part.path for part in self.partitions}) != len(self.partitions):
            raise ValueError("Partition paths must be unique")
        if len({part.sha256 for part in self.partitions}) != len(self.partitions):
            raise ValueError("Duplicate file content across partitions")
        return self


class PartitionSummary(Contract):
    partition_id: str
    split: Split
    asset_id: str
    sha256: str
    content_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    rows: int = Field(ge=3)
    first: datetime
    last: datetime
    median_interval_s: float = Field(gt=0)
    max_gap_s: float = Field(gt=0)
    missing_by_channel: dict[str, int]
    out_of_range_by_channel: dict[str, int]
    gap_count: int = Field(ge=0)


class IntakeReport(Contract):
    schema_version: Literal["1.0"] = "1.0"
    dataset_id: str
    manifest_sha256: str
    source_url: str
    license_identifier: str
    license_note: str
    isolation: Isolation
    embargo_s: int
    provenance_status: Literal["declared_unverified"] = "declared_unverified"
    analysis_status: Literal["not_connected"] = "not_connected"
    partitions: tuple[PartitionSummary, ...]


class ExternalReviewReport(Contract):
    schema_version: Literal["1.0"] = "1.0"
    dataset_id: str
    manifest_sha256: str
    partition_id: str
    asset_id: str
    file_sha256: str
    source_url: str
    license_identifier: str
    license_note: str
    provenance_status: Literal["declared_unverified"] = "declared_unverified"
    label_status: Literal["unknown"] = "unknown"
    offset: int = Field(ge=0)
    count: int = Field(ge=3, le=600)
    input_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    run: AnalysisRun
    coverage: ChannelCoverage | None = None
