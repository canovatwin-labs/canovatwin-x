"""Dependency-free inference for the packaged fault-signature classifier.

The artifact is plain JSON: feature standardisation, a small tanh MLP and a softmax head.
Its SHA-256 is pinned below, so a modified or swapped model refuses to load. Replacing the
model is a reviewed release step that also changes ENGINE_VERSION, because stored analyses
replay against the engine that produced them.
"""

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from math import exp, tanh
from typing import Literal

from pydantic import Field, model_validator

from ..contracts import Contract, FaultCode
from .features import FEATURE_NAMES, FEATURE_VERSION

ARTIFACT_NAME = "fault-signature-v2.json"
ARTIFACT_SHA256 = "41fac0f021df5706d9add13e9eef1daa5ee58a42da8eb7594604d3429c2fb30c"

# Classes that the window classifier can observe. Data-availability faults
# (missing sensors, communication loss) never reach it: quality checks catch them first.
SignatureClass = Literal[
    "normal",
    "fan_loss",
    "sensor_bias",
    "load_surge",
    "cooling_loss",
    "airflow_restriction",
    "fan_mismatch",
    "control_oscillation",
    "combined",
]
SIGNATURE_CLASSES: tuple[SignatureClass, ...] = (
    "normal",
    "fan_loss",
    "sensor_bias",
    "load_surge",
    "cooling_loss",
    "airflow_restriction",
    "fan_mismatch",
    "control_oscillation",
    "combined",
)
SIGNATURE_FAULTS: dict[str, tuple[FaultCode, ...]] = {
    "normal": (),
    "fan_loss": (FaultCode.FAN_LOSS,),
    "sensor_bias": (FaultCode.SENSOR_BIAS,),
    "load_surge": (FaultCode.LOAD_SURGE,),
    "cooling_loss": (FaultCode.COOLING_LOSS,),
    "airflow_restriction": (FaultCode.AIRFLOW_RESTRICTION,),
    "fan_mismatch": (FaultCode.FAN_MISMATCH,),
    "control_oscillation": (FaultCode.CONTROL_OSCILLATION,),
    "combined": (FaultCode.FAN_LOSS, FaultCode.COOLING_LOSS),
}


class Layer(Contract):
    weights: tuple[tuple[float, ...], ...]
    bias: tuple[float, ...]
    activation: Literal["tanh", "softmax"]


class DecisionPolicy(Contract):
    """Thresholds selected on the validation split only."""

    fault_threshold: float = Field(gt=0, lt=1)
    candidate_threshold: float = Field(gt=0, lt=1)
    report_threshold: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def ordered(self):
        if not self.report_threshold <= self.candidate_threshold:
            raise ValueError("report_threshold must not exceed candidate_threshold")
        return self


class SignatureModel(Contract):
    format: Literal["canovatwin-signature-model"] = "canovatwin-signature-model"
    format_version: Literal["1.0"] = "1.0"
    model_id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    feature_version: Literal["signature-features-1.0"]
    feature_names: tuple[str, ...]
    classes: tuple[SignatureClass, ...]
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    clip_z: float = Field(gt=0, le=50)
    ood_z_limit: float = Field(gt=0, le=100)
    layers: tuple[Layer, ...] = Field(min_length=1, max_length=4)
    decision: DecisionPolicy
    training: dict

    @model_validator(mode="after")
    def coherent(self):
        if self.feature_names != FEATURE_NAMES or self.feature_version != FEATURE_VERSION:
            raise ValueError("Model features do not match this engine's feature extractor")
        if set(self.classes) != set(SIGNATURE_CLASSES) or len(self.classes) != len(SIGNATURE_CLASSES):
            raise ValueError("Model classes must cover every signature class exactly once")
        width = len(self.feature_names)
        if len(self.mean) != width or len(self.scale) != width or any(s <= 0 for s in self.scale):
            raise ValueError("Standardisation must match the feature width with positive scales")
        for layer in self.layers:
            if any(len(row) != len(layer.bias) for row in layer.weights) or len(layer.weights) != width:
                raise ValueError("Layer shapes do not chain")
            width = len(layer.bias)
        if width != len(self.classes) or self.layers[-1].activation != "softmax":
            raise ValueError("The final layer must be a softmax over the classes")
        if any(layer.activation == "softmax" for layer in self.layers[:-1]):
            raise ValueError("Only the final layer may be a softmax")
        return self


@dataclass(frozen=True)
class SignatureScore:
    probabilities: dict[SignatureClass, float]
    max_abs_z: float
    ood_z_limit: float

    @property
    def in_distribution(self) -> bool:
        return self.max_abs_z <= self.ood_z_limit


def canonical_bytes(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def parse_artifact(raw: bytes, *, expected_sha256: str | None) -> SignatureModel:
    payload = json.loads(raw)
    digest = hashlib.sha256(canonical_bytes(payload)).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("Signature model integrity check failed")
    return SignatureModel.model_validate_json(canonical_bytes(payload))


@cache
def load_model() -> SignatureModel:
    raw = files("canovatwin.learning").joinpath("models", ARTIFACT_NAME).read_bytes()
    return parse_artifact(raw, expected_sha256=ARTIFACT_SHA256)


def model_digest() -> str:
    return ARTIFACT_SHA256


def _softmax(values: list[float]) -> list[float]:
    top = max(values)
    exps = [exp(v - top) for v in values]
    total = sum(exps)
    return [v / total for v in exps]


def score_features(features: tuple[float, ...], model: SignatureModel | None = None) -> SignatureScore:
    model = model or load_model()
    if len(features) != len(model.feature_names):
        raise ValueError("Feature vector width does not match the model")
    z = [(x - m) / s for x, m, s in zip(features, model.mean, model.scale, strict=True)]
    max_abs_z = max(abs(v) for v in z)
    activations = [max(-model.clip_z, min(model.clip_z, v)) for v in z]
    for layer in model.layers:
        columns = range(len(layer.bias))
        pre = [
            layer.bias[j] + sum(a * row[j] for a, row in zip(activations, layer.weights, strict=True))
            for j in columns
        ]
        activations = _softmax(pre) if layer.activation == "softmax" else [tanh(v) for v in pre]
    return SignatureScore(
        probabilities=dict(zip(model.classes, activations, strict=True)),
        max_abs_z=max_abs_z,
        ood_z_limit=model.ood_z_limit,
    )


@dataclass(frozen=True)
class RankedSignature:
    signature: SignatureClass
    probability: float
    assessment: Literal["candidate", "uncertain"]


def decide(score: SignatureScore, decision: DecisionPolicy) -> tuple[bool, tuple[RankedSignature, ...]]:
    """Return (fault signature present, ranked fault signatures to report).

    Physically indistinguishable faults (e.g. fan capacity loss versus a feedback/drive
    mismatch when the command never moves) keep their split probability: both are reported,
    ranked, and neither is promoted to a candidate unless it clears the candidate threshold.
    """
    fault_mass = 1.0 - score.probabilities["normal"]
    if fault_mass < decision.fault_threshold:
        return False, ()
    ranked = sorted(
        ((name, p) for name, p in score.probabilities.items() if name != "normal"),
        key=lambda item: (-item[1], SIGNATURE_CLASSES.index(item[0])),
    )
    kept = [item for item in ranked if item[1] >= decision.report_threshold] or ranked[:1]
    return True, tuple(
        RankedSignature(
            signature=name,
            probability=p,
            assessment="candidate" if p >= decision.candidate_threshold else "uncertain",
        )
        for name, p in kept
    )
