"""Labelled training data from the dynamic digital twin, with sensor-realism augmentation.

Each split draws from its own seed range, so no generated window can appear in two splits.
twin-dataset-1.1 also mixes in windows from the fixed reference generator (no actuator lag)
for training and validation only, so those near-deterministic windows never inflate the test
score.
Labels come from the generator and never enter feature extraction. Windows that fail the
runtime quality gate are dropped exactly as the analysis path would drop them, so the
classifier only learns from windows it will actually see.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from random import Random
from typing import Literal

from pydantic import Field, model_validator

from ..analysis.quality import check_quality
from ..contracts import AnalysisRequest, Contract, SensorSample, TelemetryWindow
from ..operating import ExperimentVariation, GenerationMetadata, OperatingConditions, generate_experiment_case
from ..policy import Policy
from ..state import AnalysisContext
from ..telemetry import Scenario, ScenarioCase, generate_case
from .features import FEATURE_NAMES, FEATURE_VERSION, extract_features
from .model import SIGNATURE_CLASSES

Split = Literal["train", "validation", "test"]
SPLITS: tuple[Split, ...] = ("train", "validation", "test")

_CHANNELS = (
    "inlet_c",
    "reference_inlet_c",
    "return_c",
    "supply_c",
    "ambient_c",
    "humidity_pct",
    "fan_command_pct",
    "fan_feedback_pct",
    "airflow_m3s",
    "it_load_kw",
    "cooling_kw",
)


class Range(Contract):
    low: float
    high: float

    @model_validator(mode="after")
    def ordered(self):
        if self.high < self.low:
            raise ValueError("Range is reversed")
        return self

    def draw(self, rng: Random) -> float:
        return rng.uniform(self.low, self.high)


class SplitSeeds(Contract):
    first: int = Field(ge=0, le=2**40)
    count: int = Field(ge=1, le=200_000)


class Augmentation(Contract):
    """Measurement realism applied after generation; it never changes the physical label."""

    enabled: bool = True
    reference_noise_c: Range = Range(low=0.0, high=0.15)
    air_noise_c: Range = Range(low=0.0, high=0.2)
    ambient_noise_c: Range = Range(low=0.0, high=0.3)
    humidity_noise_pct: Range = Range(low=0.0, high=1.0)
    fan_feedback_noise_pct: Range = Range(low=0.0, high=1.0)
    airflow_noise_m3s: Range = Range(low=0.0, high=0.03)
    load_noise_kw: Range = Range(low=0.0, high=0.05)
    cooling_noise_kw: Range = Range(low=0.0, high=0.1)
    gain_error: Range = Range(low=0.97, high=1.03)
    reference_offset_c: Range = Range(low=-0.3, high=0.3)


TWIN_VERSIONS = {"twin-dataset-1.0": "dynamic-1.0", "twin-dataset-1.1": "dynamic-1.1"}


class DatasetSpec(Contract):
    schema_version: Literal["1.0"] = "1.0"
    # twin-dataset-1.0 draws from the dynamic-1.0 twin, twin-dataset-1.1 from dynamic-1.1.
    generator_version: Literal["twin-dataset-1.0", "twin-dataset-1.1"] = "twin-dataset-1.1"
    dataset_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    start: datetime = datetime(2026, 1, 1, tzinfo=UTC)
    seeds: dict[Split, SplitSeeds]
    sample_count: tuple[int, int] = (60, 600)
    baseline_load_kw: Range = Range(low=2.0, high=8.0)
    ambient_c: Range = Range(low=18.0, high=40.0)
    fan_response_s: Range = Range(low=1.0, high=20.0)
    onset_fraction: Range = Range(low=0.1, high=0.85)
    severity: Range = Range(low=0.25, high=1.0)
    sensor_noise_c: Range = Range(low=0.0, high=0.5)
    # Share of train/validation windows taken from the reference generator (1.1 only).
    reference_fraction: float = Field(default=0.1, ge=0, le=0.5)
    augmentation: Augmentation = Augmentation()

    @model_validator(mode="after")
    def isolated(self):
        if set(self.seeds) != set(SPLITS):
            raise ValueError("Dataset must declare train, validation and test seed ranges")
        spans = sorted((s.first, s.first + s.count) for s in self.seeds.values())
        if any(a[1] > b[0] for a, b in zip(spans, spans[1:], strict=False)):
            raise ValueError("Seed ranges must not overlap across splits")
        low, high = self.sample_count
        if not 30 <= low <= high <= 600:
            raise ValueError("sample_count must lie within 30..600")
        if self.start.utcoffset() is None:
            raise ValueError("start must include a timezone")
        return self


@dataclass(frozen=True)
class DatasetRow:
    split: Split
    seed: int
    label: str
    features: tuple[float, ...]
    source: Literal["synthetic", "site"] = "synthetic"
    context: dict | None = None

    def to_json(self) -> dict:
        return {
            "split": self.split,
            "seed": self.seed,
            "label": self.label,
            "source": self.source,
            "features": list(self.features),
            "context": self.context or {},
        }


def _augment(case: ScenarioCase, rng: Random, spec: Augmentation) -> ScenarioCase:
    noise = {
        "inlet_c": 0.0,  # the twin already models inlet sensor noise and lag
        "reference_inlet_c": spec.reference_noise_c.draw(rng),
        "return_c": spec.air_noise_c.draw(rng),
        "supply_c": spec.air_noise_c.draw(rng),
        "ambient_c": spec.ambient_noise_c.draw(rng),
        "humidity_pct": spec.humidity_noise_pct.draw(rng),
        "fan_command_pct": 0.0,  # controller output is a digital value, not a measurement
        "fan_feedback_pct": spec.fan_feedback_noise_pct.draw(rng),
        "airflow_m3s": spec.airflow_noise_m3s.draw(rng),
        "it_load_kw": spec.load_noise_kw.draw(rng),
        "cooling_kw": spec.cooling_noise_kw.draw(rng),
    }
    gain = {
        key: spec.gain_error.draw(rng)
        for key in ("fan_feedback_pct", "airflow_m3s", "it_load_kw", "cooling_kw")
    }
    offset = spec.reference_offset_c.draw(rng)
    samples: list[SensorSample] = []
    for sample in case.window.samples:
        update = {}
        for key in _CHANNELS:
            value = getattr(sample, key)
            if value is None:
                continue
            value = value * gain.get(key, 1.0) + rng.gauss(0.0, noise[key])
            if key == "reference_inlet_c":
                value += offset
            if key in ("fan_feedback_pct", "humidity_pct"):
                value = min(100.0, max(0.0, value))
            elif key in ("airflow_m3s", "it_load_kw", "cooling_kw"):
                value = max(0.0, value)
            update[key] = value
        samples.append(sample.model_copy(update=update))
    window = TelemetryWindow(asset_id=case.window.asset_id, source=case.window.source, samples=tuple(samples))
    return ScenarioCase(
        window=window,
        fault_labels=case.fault_labels,
        fault_started_at=case.fault_started_at,
        observation_time=case.observation_time,
    )


def uses_reference(spec: DatasetSpec, split: Split, seed: int) -> bool:
    return (
        spec.generator_version != "twin-dataset-1.0"
        and split != "test"
        and Random(seed ^ 0x524546).random() < spec.reference_fraction
    )


def generate_window(
    spec: DatasetSpec, seed: int, *, reference: bool = False
) -> tuple[Scenario, ScenarioCase, dict]:
    """Deterministically draw one labelled scenario window from the seed."""
    rng = Random(seed)
    scenario = Scenario(SIGNATURE_CLASSES[rng.randrange(len(SIGNATURE_CLASSES))])
    if reference:
        count = rng.randint(*spec.sample_count)
        case = generate_case(scenario, count=count, seed=seed, start=spec.start)
        if spec.augmentation.enabled:
            case = _augment(case, rng, spec.augmentation)
        return scenario, case, {"count": count, "generator": "reference"}
    conditions = OperatingConditions(
        workload=rng.choice(("steady", "cyclic", "batch")),
        baseline_load_kw=spec.baseline_load_kw.draw(rng),
        ambient_c=spec.ambient_c.draw(rng),
        fan_response_s=spec.fan_response_s.draw(rng),
    )
    variation = ExperimentVariation(
        onset_fraction=spec.onset_fraction.draw(rng),
        severity=spec.severity.draw(rng),
        sensor_noise_c=spec.sensor_noise_c.draw(rng),
    )
    metadata = GenerationMetadata(
        scenario=scenario,
        count=rng.randint(*spec.sample_count),
        seed=seed,
        start=spec.start,
        conditions=conditions,
        generator_version=TWIN_VERSIONS[spec.generator_version],
    )
    case = generate_experiment_case(metadata, variation)
    if spec.augmentation.enabled:
        case = _augment(case, rng, spec.augmentation)
    context = {
        "count": metadata.count,
        **conditions.model_dump(),
        **variation.model_dump(exclude={"missing_fraction"}),
    }
    return scenario, case, context


def iter_rows(spec: DatasetSpec, split: Split, *, policy: Policy | None = None) -> Iterator[DatasetRow]:
    policy = policy or Policy()
    seeds = spec.seeds[split]
    for seed in range(seeds.first, seeds.first + seeds.count):
        scenario, case, context = generate_window(spec, seed, reference=uses_reference(spec, split, seed))
        request = AnalysisRequest(window=case.window, as_of=case.observation_time)
        if not check_quality(AnalysisContext("INC-dataset", request, policy)).usable:
            continue
        features = extract_features(
            case.window.samples,
            nominal_airflow_m3s=policy.nominal_airflow_m3s,
            nominal_cooling_kw=policy.nominal_cooling_kw,
        )
        yield DatasetRow(split=split, seed=seed, label=scenario.value, features=features, context=context)


def write_jsonl(rows: list[DatasetRow], destination: Path) -> None:
    if destination.exists():
        raise FileExistsError(f"{destination} already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8") as handle:
        header = {"feature_version": FEATURE_VERSION, "feature_names": list(FEATURE_NAMES)}
        handle.write(json.dumps({"header": header}) + "\n")
        for row in rows:
            handle.write(json.dumps(row.to_json(), allow_nan=False) + "\n")


def read_jsonl(source: Path) -> list[DatasetRow]:
    lines = source.read_text(encoding="utf-8").splitlines()
    header = json.loads(lines[0]).get("header", {})
    if (
        header.get("feature_version") != FEATURE_VERSION
        or tuple(header.get("feature_names", ())) != FEATURE_NAMES
    ):
        raise ValueError("Dataset features do not match this engine's feature extractor")
    rows = []
    for line in lines[1:]:
        item = json.loads(line)
        if item["split"] not in SPLITS or item["label"] not in SIGNATURE_CLASSES:
            raise ValueError("Dataset row has an unknown split or label")
        if item["source"] not in ("synthetic", "site") or len(item["features"]) != len(FEATURE_NAMES):
            raise ValueError("Dataset row has an unknown source or feature width")
        rows.append(
            DatasetRow(
                split=item["split"],
                seed=int(item["seed"]),
                label=item["label"],
                features=tuple(float(v) for v in item["features"]),
                source=item["source"],
                context=item.get("context") or None,
            )
        )
    return rows
