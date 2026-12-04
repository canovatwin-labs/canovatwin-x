"""Bridge between the analysis context and the learned fault-signature classifier.

A03 publishes the classifier output as ordinary evidence (one probability per signature
class plus the largest standardised feature distance). Later roles read those evidence
records instead of re-running the model, and F03 recomputes them from the raw window.
"""

from ..contracts import Evidence, SignalResult
from ..learning.features import extract_features, supports
from ..learning.model import SIGNATURE_CLASSES, SignatureScore, load_model, score_features
from ..state import AnalysisContext

PROBABILITY_PREFIX = "signature_p_"
DISTANCE_METRIC = "signature_max_abs_z"


def signature_metrics(ctx: AnalysisContext) -> dict[str, tuple[float, str]]:
    samples = ctx.request.window.samples
    if not supports(samples):
        return {}
    features = extract_features(
        samples,
        nominal_airflow_m3s=ctx.policy.nominal_airflow_m3s,
        nominal_cooling_kw=ctx.policy.nominal_cooling_kw,
    )
    score = score_features(features)
    metrics = {
        f"{PROBABILITY_PREFIX}{name}": (score.probabilities[name], "probability")
        for name in SIGNATURE_CLASSES
    }
    metrics[DISTANCE_METRIC] = (score.max_abs_z, "z")
    return metrics


def signature_from(signals: SignalResult | None) -> tuple[SignatureScore, dict[str, Evidence]] | None:
    """Rebuild the classifier score from A03 evidence; None when the window was not scored."""
    if signals is None:
        return None
    by_metric = {e.metric: e for e in signals.evidence}
    keys = [f"{PROBABILITY_PREFIX}{name}" for name in SIGNATURE_CLASSES]
    if DISTANCE_METRIC not in by_metric or any(key not in by_metric for key in keys):
        return None
    score = SignatureScore(
        probabilities={name: by_metric[key].value for name, key in zip(SIGNATURE_CLASSES, keys, strict=True)},
        max_abs_z=by_metric[DISTANCE_METRIC].value,
        ood_z_limit=load_model().ood_z_limit,
    )
    evidence = {name: by_metric[key] for name, key in zip(SIGNATURE_CLASSES, keys, strict=True)}
    evidence["distance"] = by_metric[DISTANCE_METRIC]
    return score, evidence
