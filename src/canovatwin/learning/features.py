"""Physically motivated, unit-normalised window features shared by training and inference.

Pure Python on purpose: the analysis path must not depend on numerical packages, and the
evidence verifier recomputes these values bit-for-bit. Every feature is a function of the
telemetry window and the nominal equipment ratings only; no label, scenario name or
generator parameter is visible here.
"""

from itertools import pairwise
from math import exp, sqrt
from statistics import fmean, pstdev

from ..contracts import SensorSample

FEATURE_VERSION = "signature-features-1.0"

# Candidate fan time constants (s) for the lag-compensated static fan map.
_FAN_TAUS = (1, 2, 3, 4, 6, 8, 11, 15, 20)

FEATURE_NAMES = (
    "inlet_rise_c",
    "reference_rise_c",
    "inlet_slope_c_per_min",
    "sensor_gap_late_c",
    "sensor_gap_change_c",
    "fan_tracking_error_late",
    "fan_ratio_late",
    "fan_ratio_change",
    "fan_feedback_std_late",
    "fan_feedback_late",
    "fan_command_change",
    "airflow_efficiency_late",
    "airflow_efficiency_change",
    "cooling_efficiency_late",
    "cooling_efficiency_change",
    "load_change_relative",
    "load_change_nominal",
    "fan_command_range_late",
    "fan_command_reversal_rate",
    "air_delta_t_change_c",
    "cooling_margin_late",
    "fan_map_gain_tail",
    "fan_map_offset_tail",
    "fan_map_excitation_tail",
    "fan_map_identified_tail",
    "fan_map_residual_tail",
    "fan_map_gain_half",
    "fan_map_offset_half",
    "fan_map_excitation_half",
    "fan_map_identified_half",
    "fan_map_residual_half",
    "fan_dynamics_gain",
    "fan_dynamics_offset",
    "fan_dynamics_identified",
)

_REQUIRED = (
    "inlet_c",
    "reference_inlet_c",
    "return_c",
    "supply_c",
    "fan_command_pct",
    "fan_feedback_pct",
    "airflow_m3s",
    "it_load_kw",
    "cooling_kw",
)


def _clip(value: float, limit: float = 3.0) -> float:
    return max(-limit, min(limit, value))


def _mean(rows: tuple[SensorSample, ...], field: str) -> float:
    return fmean(getattr(s, field) for s in rows)


def _linear_fit(x: list[float], y: list[float]) -> tuple[float, float]:
    mx, my = fmean(x), fmean(y)
    vx = sum((a - mx) ** 2 for a in x)
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True)) / vx
    return slope, my - slope * mx


def _fan_map(commands: list[float], feedback: list[float], tail: int) -> list[float]:
    """Fit feedback ~= gain * lag(command, tau) + offset over the tail, choosing tau by SSE.

    A pure loss of fan capacity scales the static map (offset ~ 0); a feedback/drive
    mismatch pulls it toward a fixed speed (positive offset, lower gain). The lag state
    starts at the first feedback value, so pre-fault samples anchor the filter.
    """
    best: tuple[float, float, float, float, float] | None = None
    for tau in _FAN_TAUS:
        decay = exp(-1.0 / tau)
        state = feedback[0]
        lagged = []
        for command in commands:
            state = command + (state - command) * decay
            lagged.append(state)
        x, y = lagged[-tail:], feedback[-tail:]
        excitation = pstdev(x)
        if excitation < 0.3:
            gain = fmean(y) / max(fmean(x), 1.0)
            offset = 0.0
            identified = 0.0
        else:
            gain, offset = _linear_fit(x, y)
            identified = 1.0
        sse = sum((b - gain * a - offset) ** 2 for a, b in zip(x, y, strict=True))
        if best is None or sse < best[0] - 1e-9:
            best = (sse, gain, offset, excitation, identified)
    assert best is not None
    sse, gain, offset, excitation, identified = best
    return [
        _clip(gain),
        _clip(offset / 100),
        excitation / 100,
        identified,
        sqrt(sse / tail) / 100,
    ]


def _solve3(a: list[list[float]], b: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting for a 3x3 system."""
    m = [row[:] + [value] for row, value in zip(a, b, strict=True)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-9:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(3):
            if r != col:
                factor = m[r][col] / m[col][col]
                m[r] = [x - factor * y for x, y in zip(m[r], m[col], strict=True)]
    return [m[i][3] / m[i][i] for i in range(3)]


def _fan_dynamics(commands: list[float], feedback: list[float]) -> list[float]:
    """Identify fb[t+1]-fb[t] = a*(k*cmd[t] + b - fb[t]) by least squares; returns k, b/100."""
    rows = [(c, 1.0, f) for c, f in zip(commands[:-1], feedback[:-1], strict=True)]
    deltas = [b - a for a, b in pairwise(feedback)]
    if len(deltas) < 6 or pstdev(commands[:-1]) < 0.1:
        return [0.0, 0.0, 0.0]
    normal = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
    rhs = [sum(r[i] * d for r, d in zip(rows, deltas, strict=True)) for i in range(3)]
    beta = _solve3(normal, rhs)
    if beta is None or -beta[2] < 1e-3:
        return [0.0, 0.0, 0.0]
    rate = -beta[2]
    return [_clip(beta[0] / rate), _clip(beta[1] / rate / 100), 1.0]


def supports(samples: tuple[SensorSample, ...]) -> bool:
    """Features need complete channels and at least nine samples (three per third)."""
    return len(samples) >= 9 and all(getattr(s, field) is not None for s in samples for field in _REQUIRED)


def extract_features(
    samples: tuple[SensorSample, ...], *, nominal_airflow_m3s: float, nominal_cooling_kw: float
) -> tuple[float, ...]:
    if not supports(samples):
        raise ValueError("Signature features require complete telemetry with at least nine samples")
    n = max(3, len(samples) // 3)
    early, late = samples[:n], samples[-n:]
    inlet = [s.inlet_c for s in samples]
    times = [(s.timestamp - samples[0].timestamp).total_seconds() for s in samples]
    slope, _ = _linear_fit(times, inlet) if pstdev(times) > 0 else (0.0, 0.0)

    fb_late, fb_early = _mean(late, "fan_feedback_pct"), _mean(early, "fan_feedback_pct")
    cmd_late, cmd_early = _mean(late, "fan_command_pct"), _mean(early, "fan_command_pct")
    flow_late, flow_early = _mean(late, "airflow_m3s"), _mean(early, "airflow_m3s")
    cool_late, cool_early = _mean(late, "cooling_kw"), _mean(early, "cooling_kw")
    load_late, load_early = _mean(late, "it_load_kw"), _mean(early, "it_load_kw")

    def airflow_efficiency(flow: float, feedback: float) -> float:
        return flow / max(feedback / 100 * nominal_airflow_m3s, 1e-3)

    def cooling_efficiency(cooling: float, flow: float) -> float:
        return cooling / max(flow / nominal_airflow_m3s * nominal_cooling_kw, 1e-3)

    late_commands = [s.fan_command_pct for s in late]
    moves = [b - a for a, b in pairwise(late_commands) if abs(b - a) > 0.5]
    reversals = sum(a * b < 0 for a, b in pairwise(moves))
    gap_late = fmean(s.inlet_c - s.reference_inlet_c for s in late)
    gap_early = fmean(s.inlet_c - s.reference_inlet_c for s in early)
    delta_t_late = fmean(s.return_c - s.supply_c for s in late)
    delta_t_early = fmean(s.return_c - s.supply_c for s in early)
    ratio_late = fb_late / max(cmd_late, 1.0)
    ratio_early = fb_early / max(cmd_early, 1.0)
    aeff_late = airflow_efficiency(flow_late, fb_late)
    ceff_late = cooling_efficiency(cool_late, flow_late)

    commands = [s.fan_command_pct for s in samples]
    feedback = [s.fan_feedback_pct for s in samples]
    tail = max(15, len(samples) // 4)
    values = (
        _mean(late, "inlet_c") - _mean(early, "inlet_c"),
        _mean(late, "reference_inlet_c") - _mean(early, "reference_inlet_c"),
        slope * 60,
        gap_late,
        gap_late - gap_early,
        (cmd_late - fb_late) / 100,
        ratio_late,
        ratio_late - ratio_early,
        pstdev(s.fan_feedback_pct for s in late) / 100,
        fb_late / 100,
        (cmd_late - cmd_early) / 100,
        aeff_late,
        aeff_late - airflow_efficiency(flow_early, fb_early),
        ceff_late,
        ceff_late - cooling_efficiency(cool_early, flow_early),
        (load_late - load_early) / max(load_early, 0.1),
        (load_late - load_early) / nominal_cooling_kw,
        (max(late_commands) - min(late_commands)) / 100,
        reversals / n,
        delta_t_late - delta_t_early,
        (cool_late - load_late) / nominal_cooling_kw,
        *_fan_map(commands, feedback, min(tail, len(samples))),
        *_fan_map(commands, feedback, len(samples) // 2),
        *_fan_dynamics(commands[-tail:], feedback[-tail:]),
    )
    assert len(values) == len(FEATURE_NAMES)
    return tuple(float(v) for v in values)
