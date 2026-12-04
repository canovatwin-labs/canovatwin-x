"""Estimate when the window's behaviour changed, from telemetry alone.

Each candidate series is a physical ratio or difference that steps when a fault class
starts (fan tracking, airflow and cooling efficiency, sensor gap, load, command
activity). For every series the best single mean-shift split is found; the strongest
split wins if its effect size clears a fixed bar. Ground-truth onsets are never read.
"""

from math import sqrt

from ..contracts import SensorSample
from ..state import AnalysisContext

ONSET_METRIC = "change_onset_s"
STRENGTH_METRIC = "change_onset_strength"
MIN_EFFECT = 3.0


def _series(samples: tuple[SensorSample, ...], nominal_airflow: float, nominal_cooling: float):
    def ratio(numerator: float, denominator: float) -> float:
        return numerator / max(denominator, 1e-6)

    # Each series carries a noise floor in its own unit (about sensor resolution), so a
    # perfectly smooth window cannot turn a negligible shift into a large effect size.
    yield [s.fan_feedback_pct / max(s.fan_command_pct, 1.0) for s in samples], 0.02
    yield [ratio(s.airflow_m3s, nominal_airflow * s.fan_feedback_pct / 100) for s in samples], 0.02
    yield [ratio(s.cooling_kw, nominal_cooling * s.airflow_m3s / nominal_airflow) for s in samples], 0.02
    yield [s.inlet_c - s.reference_inlet_c for s in samples], 0.1
    yield [s.it_load_kw for s in samples], 0.05
    # Command activity (%/s), averaged over a 10 s trailing window so an oscillation reads as a level.
    commands = [s.fan_command_pct for s in samples]
    steps = [0.0] + [abs(b - a) for a, b in zip(commands, commands[1:], strict=False)]
    yield [sum(steps[max(0, i - 9) : i + 1]) / (i + 1 - max(0, i - 9)) for i in range(len(steps))], 1.0


def _best_split(values: list[float], margin: int, floor: float) -> tuple[int, float]:
    """Index and effect size (mean shift / pooled within-segment std) of the best split."""
    n = len(values)
    prefix, squares = [0.0], [0.0]
    for value in values:
        prefix.append(prefix[-1] + value)
        squares.append(squares[-1] + value * value)
    best_index, best_effect = 0, 0.0
    for k in range(margin, n - margin + 1):
        left, right = prefix[k], prefix[n] - prefix[k]
        left_mean, right_mean = left / k, right / (n - k)
        within = (squares[k] - left * left_mean) + (squares[n] - squares[k] - right * right_mean)
        pooled = sqrt(max(within, 0.0) / (n - 2))
        effect = abs(right_mean - left_mean) / max(pooled, floor)
        if effect > best_effect:
            best_index, best_effect = k, effect
    return best_index, best_effect


def onset_metrics(ctx: AnalysisContext) -> dict[str, tuple[float, str]]:
    samples = ctx.request.window.samples
    if len(samples) < 30:
        return {}
    margin = max(5, len(samples) // 10)
    best_index, best_effect = 0, 0.0
    for values, floor in _series(samples, ctx.policy.nominal_airflow_m3s, ctx.policy.nominal_cooling_kw):
        index, effect = _best_split(values, margin, floor)
        if effect > best_effect:
            best_index, best_effect = index, effect
    if best_effect < MIN_EFFECT:
        return {}
    elapsed = (samples[best_index].timestamp - samples[0].timestamp).total_seconds()
    return {ONSET_METRIC: (elapsed, "s"), STRENGTH_METRIC: (best_effect, "sigma")}
