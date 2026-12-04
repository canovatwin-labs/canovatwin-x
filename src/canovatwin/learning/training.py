"""Offline training of the fault-signature classifier (requires the optional numpy extra).

Model selection, early stopping and decision thresholds use the validation split only. The
test split is scored once, after every choice is frozen, and is reported as-is.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from math import log, sqrt
from statistics import fmean

from ..contracts import FaultCode
from .dataset import DatasetRow
from .features import FEATURE_NAMES, FEATURE_VERSION
from .model import (
    SIGNATURE_CLASSES,
    SIGNATURE_FAULTS,
    DecisionPolicy,
    SignatureModel,
    decide,
    score_features,
)


def fault_codes(signature: str) -> tuple[FaultCode, ...]:
    return SIGNATURE_FAULTS[signature]


def _numpy():
    try:
        import numpy
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise RuntimeError("Training requires numpy: uv sync --extra train") from exc
    return numpy


@dataclass(frozen=True)
class TrainingConfig:
    hidden: Sequence[int] = (32, 64)
    l2: Sequence[float] = (1e-4, 1e-3)
    learning_rate: float = 3e-3
    max_epochs: int = 6000
    patience: int = 400
    seed: int = 20261203
    clip_z: float = 8.0
    ood_z_limit: float = 25.0
    # Site windows are scarce and closer to deployment; repeat them in the training split.
    site_weight: int = 5
    # Operator trust budget: normal windows that may raise a fault alarm on validation.
    max_false_alarm_rate: float = 0.02


def _matrices(rows: Sequence[DatasetRow]):
    np = _numpy()
    x = np.array([row.features for row in rows], dtype=float)
    y = np.array([SIGNATURE_CLASSES.index(row.label) for row in rows], dtype=int)
    return x, y


def _fit(x, y, xv, yv, *, hidden: int, l2: float, config: TrainingConfig):
    np = _numpy()
    rng = np.random.default_rng(config.seed + hidden)
    classes = len(SIGNATURE_CLASSES)
    w1 = rng.normal(0.0, np.sqrt(2.0 / x.shape[1]), (x.shape[1], hidden))
    b1 = np.zeros(hidden)
    w2 = rng.normal(0.0, np.sqrt(1.0 / hidden), (hidden, classes))
    b2 = np.zeros(classes)
    params = [w1, b1, w2, b2]
    first = [np.zeros_like(p) for p in params]
    second = [np.zeros_like(p) for p in params]
    targets = np.eye(classes)[y]

    def forward(inputs, ps):
        hidden_out = np.tanh(inputs @ ps[0] + ps[1])
        logits = hidden_out @ ps[2] + ps[3]
        logits -= logits.max(axis=1, keepdims=True)
        probs = np.exp(logits)
        return hidden_out, probs / probs.sum(axis=1, keepdims=True)

    best = (float("inf"), [p.copy() for p in params], 0)
    for epoch in range(1, config.max_epochs + 1):
        hidden_out, probs = forward(x, params)
        grad = (probs - targets) / len(x)
        grads = [None, None, hidden_out.T @ grad + l2 * params[2], grad.sum(axis=0)]
        back = grad @ params[2].T * (1.0 - hidden_out**2)
        grads[0] = x.T @ back + l2 * params[0]
        grads[1] = back.sum(axis=0)
        for i, g in enumerate(grads):
            first[i] = 0.9 * first[i] + 0.1 * g
            second[i] = 0.999 * second[i] + 0.001 * g * g
            corrected = first[i] / (1 - 0.9**epoch)
            params[i] -= config.learning_rate * corrected / (np.sqrt(second[i] / (1 - 0.999**epoch)) + 1e-8)
        if epoch % 20 == 0:
            _, val_probs = forward(xv, params)
            loss = float(-np.mean(np.log(val_probs[np.arange(len(yv)), yv] + 1e-12)))
            if loss < best[0] - 1e-5:
                best = (loss, [p.copy() for p in params], epoch)
            elif epoch - best[2] >= config.patience:
                break
    return best


def _label_sets(rows, scores, decision: DecisionPolicy):
    predicted, truth, ranked_all = [], [], []
    for row, score in zip(rows, scores, strict=True):
        alarm, ranked = decide(score, decision)
        codes = tuple(dict.fromkeys(code for item in ranked for code in fault_codes(item.signature)))
        predicted.append((alarm, codes))
        ranked_all.append(ranked)
        truth.append(fault_codes(row.label))
    return predicted, truth, ranked_all


def multilabel_metrics(predicted, truth) -> dict:
    labels = sorted(
        {code for codes in truth for code in codes} | {c for _, codes in predicted for c in codes}
    )
    per_label, f1s = {}, []
    for label in labels:
        tp = sum(label in p and label in t for (_, p), t in zip(predicted, truth, strict=True))
        fp = sum(label in p and label not in t for (_, p), t in zip(predicted, truth, strict=True))
        fn = sum(label not in p and label in t for (_, p), t in zip(predicted, truth, strict=True))
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
        per_label[label.value] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }
        if f1 is not None:
            f1s.append(f1)
    alarm_tp = sum(a and bool(t) for (a, _), t in zip(predicted, truth, strict=True))
    alarm_fp = sum(a and not t for (a, _), t in zip(predicted, truth, strict=True))
    alarm_fn = sum(not a and bool(t) for (a, _), t in zip(predicted, truth, strict=True))
    alarm_tn = sum(not a and not t for (a, _), t in zip(predicted, truth, strict=True))
    exact = sum(set(p) == set(t) for (_, p), t in zip(predicted, truth, strict=True))
    return {
        "windows": len(truth),
        "macro_f1": fmean(f1s) if f1s else None,
        "exact_set_accuracy": exact / len(truth),
        "alarm": {
            "precision": alarm_tp / (alarm_tp + alarm_fp) if alarm_tp + alarm_fp else None,
            "recall": alarm_tp / (alarm_tp + alarm_fn) if alarm_tp + alarm_fn else None,
            "false_alarm_rate": alarm_fp / (alarm_fp + alarm_tn) if alarm_fp + alarm_tn else None,
        },
        "labels": per_label,
    }


def classification_metrics(rows, model: SignatureModel) -> dict:
    """Top-k accuracy, per-class precision/recall, confusion matrix and calibration error."""
    names = SIGNATURE_CLASSES
    confusion = {a: dict.fromkeys(names, 0) for a in names}
    top1 = top2 = 0
    log_loss = 0.0
    bins = [[0, 0.0, 0.0] for _ in range(10)]
    for row in rows:
        probs = score_features(row.features, model).probabilities
        order = sorted(names, key=lambda name: -probs[name])
        confusion[row.label][order[0]] += 1
        top1 += order[0] == row.label
        top2 += row.label in order[:2]
        log_loss -= log(max(probs[row.label], 1e-12))
        confidence = probs[order[0]]
        bucket = bins[min(9, int(confidence * 10))]
        bucket[0] += 1
        bucket[1] += confidence
        bucket[2] += order[0] == row.label
    total = len(rows)
    per_class = {}
    for name in names:
        tp = confusion[name][name]
        predicted = sum(confusion[a][name] for a in names)
        actual = sum(confusion[name].values())
        per_class[name] = {
            "support": actual,
            "precision": tp / predicted if predicted else None,
            "recall": tp / actual if actual else None,
        }
    ece = sum(abs(b[1] - b[2]) for b in bins if b[0]) / total
    return {
        "windows": total,
        "top1_accuracy": top1 / total,
        "top2_accuracy": top2 / total,
        "log_loss": log_loss / total,
        "expected_calibration_error": ece,
        "per_class": per_class,
        "confusion": confusion,
    }


def wilson_upper(failures: int, trials: int, z: float = 1.96) -> float:
    """Upper end of the 95 % Wilson interval for a rate observed as failures/trials."""
    if trials == 0:
        return 1.0
    rate = failures / trials
    centre = rate + z * z / (2 * trials)
    spread = z * sqrt(rate * (1 - rate) / trials + z * z / (4 * trials * trials))
    return (centre + spread) / (1 + z * z / trials)


def _tune_decision(rows, model: SignatureModel, max_false_alarm_rate: float) -> DecisionPolicy:
    """Maximise validation macro F1 among thresholds within the false-alarm budget.

    The budget applies to the 95 % upper bound of the validation false-alarm rate, not to
    the observed rate: a few hundred normal windows cannot pin the rate down more tightly,
    and the chosen threshold should still hold on data it has not seen.
    If no setting meets the budget, the lowest false-alarm setting wins instead.
    """
    scores = [score_features(row.features, model) for row in rows]
    normals = sum(not codes for codes in (fault_codes(row.label) for row in rows))
    best = None
    for fault in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        for report in (0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5):
            for candidate in (0.5, 0.6, 0.7, 0.8):
                if report > candidate:
                    continue
                decision = DecisionPolicy(
                    fault_threshold=fault, candidate_threshold=candidate, report_threshold=report
                )
                predicted, truth, _ = _label_sets(rows, scores, decision)
                metrics = multilabel_metrics(predicted, truth)
                false_alarms = wilson_upper(
                    sum(alarm and not codes for (alarm, _), codes in zip(predicted, truth, strict=True)),
                    normals,
                )
                key = (
                    false_alarms <= max_false_alarm_rate,
                    -false_alarms if false_alarms > max_false_alarm_rate else 0.0,
                    round(metrics["macro_f1"] or 0.0, 6),
                    round(metrics["exact_set_accuracy"], 6),
                    -(metrics["alarm"]["false_alarm_rate"] or 0.0),
                    fault,
                    candidate,
                )
                if best is None or key > best[0]:
                    best = (key, decision)
    assert best is not None
    return best[1]


def train(
    rows: Sequence[DatasetRow], *, model_id: str, provenance: dict, config: TrainingConfig | None = None
) -> tuple[SignatureModel, dict]:
    config = config or TrainingConfig()
    np = _numpy()
    by_split = {
        split: [row for row in rows if row.split == split] for split in ("train", "validation", "test")
    }
    if any(not part for part in by_split.values()):
        raise ValueError("Training needs non-empty train, validation and test splits")
    for split, part in by_split.items():
        missing = set(SIGNATURE_CLASSES) - {row.label for row in part}
        if missing and split == "train":
            raise ValueError(f"Training split lacks classes: {sorted(missing)}")
    weighted = [
        row for row in by_split["train"] for _ in range(config.site_weight if row.source == "site" else 1)
    ]
    x, y = _matrices(weighted)
    xv, yv = _matrices(by_split["validation"])
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale < 1e-9] = 1.0

    def standardise(m):
        return np.clip((m - mean) / scale, -config.clip_z, config.clip_z)

    zt, zv = standardise(x), standardise(xv)
    candidates = []
    for hidden in config.hidden:
        for l2 in config.l2:
            loss, params, epoch = _fit(zt, y, zv, yv, hidden=hidden, l2=l2, config=config)
            candidates.append((loss, hidden, l2, epoch, params))
    loss, hidden, l2, epoch, params = min(candidates, key=lambda item: item[0])
    placeholder = DecisionPolicy(fault_threshold=0.5, candidate_threshold=0.6, report_threshold=0.2)
    payload = {
        "model_id": model_id,
        "feature_version": FEATURE_VERSION,
        "feature_names": list(FEATURE_NAMES),
        "classes": list(SIGNATURE_CLASSES),
        "mean": [float(v) for v in mean],
        "scale": [float(v) for v in scale],
        "clip_z": config.clip_z,
        "ood_z_limit": config.ood_z_limit,
        "layers": [
            {"weights": params[0].tolist(), "bias": params[1].tolist(), "activation": "tanh"},
            {"weights": params[2].tolist(), "bias": params[3].tolist(), "activation": "softmax"},
        ],
        "decision": placeholder.model_dump(),
        "training": {},
    }
    draft = SignatureModel.model_validate_json(json.dumps(payload))
    decision = _tune_decision(by_split["validation"], draft, config.max_false_alarm_rate)
    selection = {
        "hidden_units": hidden,
        "l2": l2,
        "best_epoch": epoch,
        "validation_log_loss": loss,
        "searched": [
            {"hidden_units": h, "l2": r, "validation_log_loss": v, "best_epoch": e}
            for v, h, r, e, _ in candidates
        ],
    }
    payload["decision"] = decision.model_dump()
    payload["training"] = {"provenance": provenance, "selection": selection, "seed": config.seed}
    model = SignatureModel.model_validate_json(json.dumps(payload))
    report = {"model_id": model_id, "selection": selection, "decision": decision.model_dump(), "splits": {}}
    for split, part in by_split.items():
        scores = [score_features(row.features, model) for row in part]
        predicted, truth, _ = _label_sets(part, scores, decision)
        report["splits"][split] = {
            "classification": classification_metrics(part, model),
            "diagnosis": multilabel_metrics(predicted, truth),
        }
    site = {split: [row for row in part if row.source == "site"] for split, part in by_split.items()}
    if any(site.values()):
        report["site"] = {}
        for split, part in site.items():
            if not part:
                continue
            scores = [score_features(row.features, model) for row in part]
            predicted, truth, _ = _label_sets(part, scores, decision)
            report["site"][split] = {
                "classification": classification_metrics(part, model),
                "diagnosis": multilabel_metrics(predicted, truth),
            }
    payload["training"]["metrics"] = {
        split: {
            "top1_accuracy": values["classification"]["top1_accuracy"],
            "top2_accuracy": values["classification"]["top2_accuracy"],
            "macro_f1": values["diagnosis"]["macro_f1"],
            "windows": values["classification"]["windows"],
        }
        for split, values in report["splits"].items()
    }
    return SignatureModel.model_validate_json(json.dumps(payload)), report
