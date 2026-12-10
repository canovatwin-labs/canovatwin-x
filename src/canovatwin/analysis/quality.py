"""Data quality remains reportable even when physical diagnosis is impossible."""

from itertools import pairwise
from statistics import fmean

from ..contracts import PARTIAL_CLEAR, Observation, QualityResult
from ..state import AnalysisContext
from .shared import capacity_note, evidence_for

# Illustrative sensor operating bounds; not manufacturer limits.
BOUNDS = {
    "inlet_c": (-20, 80),
    "reference_inlet_c": (-20, 80),
    "return_c": (-20, 100),
    "supply_c": (-20, 80),
    "ambient_c": (-40, 80),
    "humidity_pct": (0, 100),
    "fan_command_pct": (0, 100),
    "fan_feedback_pct": (0, 100),
    "airflow_m3s": (0, 20),
    "it_load_kw": (0, 1000),
    "cooling_kw": (0, 1000),
}


# Same-zone temperature sensors checked against each other: (sensor, companion, label).
UNCHANGED_SENSORS = (
    ("inlet_c", "reference_inlet_c", "Giriş sıcaklık sensörü", "referans sensör"),
    ("reference_inlet_c", "inlet_c", "Referans sıcaklık sensörü", "giriş sensörü"),
)
# Rounded readings differ by float noise (0.30000000000000004); it must not decide a check.
STEP_TOLERANCE_C = 1e-6


def temperature_step_c(samples, fields=("inlet_c", "reference_inlet_c")) -> float:
    """The data's measurement step: the smallest change between consecutive readings.

    A 0.5 °C sensor only ever changes in 0.5 °C steps; continuous readings give a step
    near zero. With two sensors the coarser one counts.
    """
    steps = []
    for field in fields:
        values = [v for s in samples if (v := getattr(s, field)) is not None]
        changes = [abs(b - a) for a, b in pairwise(values) if abs(b - a) > STEP_TOLERANCE_C]
        if changes:
            steps.append(min(changes))
    return max(steps, default=0.0)


def companion_change_c(policy, step_c: float | None) -> float:
    """How far the companion must move before an unchanged sensor counts as frozen.

    A sensor that repeats one reading may still have moved by up to one step, and the
    companion's own reading hides up to one step. Asking the companion for three steps
    leaves at least one step of real movement the repeating sensor did not show.
    """
    if policy.unchanged_step_factor is None or step_c is None:
        return policy.unchanged_companion_c
    return max(policy.unchanged_companion_c, policy.unchanged_step_factor * step_c)


def unchanged_s(samples, field: str, companion: str, min_change_c: float) -> float:
    """Longest span in seconds over which ``field`` repeats one value while ``companion`` moves.

    A frozen sensor keeps reporting its last value. A sensor with 0.1 °C resolution in a
    steady room also repeats for minutes, so a span only counts when the same-zone
    companion sensor changed by at least ``min_change_c`` during it.
    """
    longest, run = 0.0, []
    for sample in (*samples, None):
        value = None if sample is None else getattr(sample, field)
        if run and (value is None or value != getattr(run[0], field)):
            moved = [v for s in run if (v := getattr(s, companion)) is not None]
            if moved and max(moved) - min(moved) >= min_change_c:
                longest = max(longest, (run[-1].timestamp - run[0].timestamp).total_seconds())
            run = []
        if value is not None:
            run.append(sample)
    return longest


def measurement_step_c(samples, policy) -> float | None:
    """The step the frozen rule uses: the data's own, never finer than the declared resolution.

    A steady short window may never show the sensor's full step; the asset configuration
    (``temperature_resolution_c``) then sets the floor. None when the step rule is off.
    """
    if policy.unchanged_step_factor is None:
        return None
    return max(temperature_step_c(samples), policy.temperature_resolution_c or 0.0)


def unchanged_metrics(samples, policy) -> dict[str, tuple[float, str]]:
    """Frozen-sensor metrics: each sensor's longest unchanged span and the data's step."""
    step = measurement_step_c(samples, policy)
    # Engine 0.7.0 compared against the fixed change exactly; its replays keep that.
    limit = companion_change_c(policy, step) - (0.0 if step is None else STEP_TOLERANCE_C)
    metrics = {
        f"{field.removesuffix('_c')}_unchanged_s": (unchanged_s(samples, field, companion, limit), "s")
        for field, companion, *_ in UNCHANGED_SENSORS
    }
    return metrics if step is None else metrics | {"temperature_step_c": (step, "degC")}


def inlet_without_reference_metrics(samples, policy, *, supply: bool) -> dict[str, tuple[float, str]]:
    """Engine 0.12.0: the inlet of a source with no reference sensor.

    With the supply air measured, the inlet counts as unchanged while the supply moved; the
    inlet follows the supply in the same air path. Without a companion only one sign is
    left: the inlet shows one value for the whole window (``inlet_constant_s`` is then the
    window's span, else 0).
    """
    step = measurement_step_c(samples, policy)
    limit = companion_change_c(policy, step) - (0.0 if step is None else STEP_TOLERANCE_C)
    values = [s.inlet_c for s in samples if s.inlet_c is not None]
    span = (samples[-1].timestamp - samples[0].timestamp).total_seconds()
    metrics = {"inlet_constant_s": (span if values and len(set(values)) == 1 else 0.0, "s")}
    if supply:
        metrics["inlet_unchanged_s"] = (unchanged_s(samples, "inlet_c", "supply_c", limit), "s")
    return metrics if step is None else metrics | {"temperature_step_c": (step, "degC")}


def measured_channels(ctx: AnalysisContext) -> tuple[str, ...]:
    """Channels the source claims to measure; declared-unmeasured ones are not sensor loss."""
    unmeasured = set(ctx.request.window.unmeasured)
    return tuple(field for field in BOUNDS if field not in unmeasured)


def quality_metrics(ctx: AnalysisContext) -> dict[str, tuple[float, str]]:
    window = ctx.request.window
    samples = window.samples
    timestamps = [s.timestamp for s in samples]
    gaps = [(b - a).total_seconds() for a, b in pairwise(timestamps)]
    measured = measured_channels(ctx)
    missing = sum(getattr(s, field) is None for s in samples for field in measured)
    invalid = sum(
        value is not None and not low <= value <= high
        for s in samples
        for field, (low, high) in BOUNDS.items()
        for value in (getattr(s, field),)
    )
    declared = {"unmeasured_channels": (float(len(window.unmeasured)), "count")} if window.unmeasured else {}
    p = ctx.policy
    both = {"inlet_c", "reference_inlet_c"} <= set(measured)
    unchanged = unchanged_metrics(samples, p) if p.max_unchanged_s is not None and both else {}
    if p.max_unchanged_s is not None and p.inlet_without_reference and not both and "inlet_c" in measured:
        unchanged = inlet_without_reference_metrics(samples, p, supply="supply_c" in measured)
    count = {"sample_count": (float(len(samples)), "count")} if p.min_clear_samples is not None else {}
    return {
        "missing_values": (float(missing), "count"),
        "out_of_range_values": (float(invalid), "count"),
        "air_temperature_order_violations": (
            float(
                sum(
                    s.supply_c is not None and s.return_c is not None and s.return_c < s.supply_c - 0.5
                    for s in samples
                )
            ),
            "count",
        ),
        "duplicate_sample_ids": (float(len(samples) - len({s.sample_id for s in samples})), "count"),
        "non_increasing_timestamps": (float(sum(gap <= 0 for gap in gaps)), "count"),
        "max_gap_s": (max(gaps), "s"),
        "window_span_s": ((max(timestamps) - min(timestamps)).total_seconds(), "s"),
        "latest_age_s": ((ctx.request.as_of - max(timestamps)).total_seconds(), "s"),
        **declared,
        **unchanged,
        **count,
    }


def measured_trend_metrics(ctx: AnalysisContext) -> dict[str, tuple[float, str]]:
    """Inlet rise and peak (and load change) on a partial source's own channels.

    The same statistics A03 computes on a complete window: the last third's mean minus the
    first third's. Empty unless the rule is on, the source declares channels unmeasured and
    it measures the inlet.
    """
    window = ctx.request.window
    measured = measured_channels(ctx)
    if not ctx.policy.measured_only_anomaly or not window.unmeasured or "inlet_c" not in measured:
        return {}
    samples = window.samples
    inlet = [s.inlet_c for s in samples]
    if any(value is None for value in inlet):
        return {}
    n = max(1, len(samples) // 3)
    metrics = {
        "inlet_rise_c": (fmean(inlet[-n:]) - fmean(inlet[:n]), "degC"),
        "inlet_max_c": (max(inlet), "degC"),
    }
    if ctx.policy.low_inlet_c is not None:
        metrics["inlet_min_c"] = (min(inlet), "degC")
    pairs = [(s.return_c, s.supply_c) for s in samples]
    if (
        ctx.policy.min_air_delta_c is not None
        and {"return_c", "supply_c"} <= set(measured)
        and all(None not in pair for pair in pairs)
    ):
        metrics["air_delta_c"] = (fmean(back - out for back, out in pairs), "degC")
    load = [s.it_load_kw for s in samples]
    if "it_load_kw" in measured and None not in load:
        metrics["load_increase_kw"] = (fmean(load[-n:]) - fmean(load[:n]), "kW")
        if ctx.policy.capacity_use_ratio is not None:
            metrics["cooling_capacity_use"] = (fmean(load[-n:]) / ctx.policy.nominal_cooling_kw, "ratio")
    return metrics


def _duration(seconds: float) -> str:
    minutes = seconds / 60
    return f"{minutes:.0f} dakikalık" if minutes < 120 else f"{minutes / 60:.0f} saatlik"


def measured_anomalies(ctx, metrics, by_metric) -> tuple[Observation, ...]:
    """Anomalies on the measured channels of a source that is unusable only because it
    declares channels unmeasured. They say what changed, never why."""
    p = ctx.policy
    if "inlet_rise_c" not in metrics:
        return ()
    span = metrics["window_span_s"][0]
    rise, peak = metrics["inlet_rise_c"][0], metrics["inlet_max_c"][0]
    found = []
    if rise >= p.temperature_rise_c:
        found.append(
            Observation(
                code="MEASURED_TEMPERATURE_RISE",
                message=f"Giriş sıcaklığı {_duration(span)} pencerede ortalama {_decimal(round(rise, 1))} °C "
                "yükseldi (ilk üçte birden son üçte bire). Ölçülmeyen kanallar yüzünden neden belirlenemedi.",
                evidence_ids=(by_metric["inlet_rise_c"], by_metric["window_span_s"]),
            )
        )
    if peak >= p.high_inlet_c:
        found.append(
            Observation(
                code="MEASURED_HIGH_TEMPERATURE",
                message=f"Giriş sıcaklığı {_decimal(round(peak, 1))} °C'ye ulaştı (örnek eşik "
                f"{_decimal(p.high_inlet_c)} °C). Ölçülmeyen kanallar yüzünden neden belirlenemedi.",
                evidence_ids=(by_metric["inlet_max_c"],),
            )
        )
    heating = bool(found)
    low = metrics.get("inlet_min_c", (None,))[0]
    if low is not None and low < p.low_inlet_c:
        found.append(
            Observation(
                code="MEASURED_LOW_TEMPERATURE",
                message=f"Giriş sıcaklığı en düşük {_decimal(round(low, 1))} °C oldu (örnek alt sınır "
                f"{_decimal(p.low_inlet_c)} °C); veri merkezi girişi için olağan değil. Sensörün birimi ve "
                "kanal eşlemesi kontrol edilmeli. Ölçülmeyen kanallar yüzünden neden belirlenemedi.",
                evidence_ids=(by_metric["inlet_min_c"],),
            )
        )
    delta = metrics.get("air_delta_c", (None,))[0]
    if delta is not None and delta < p.min_air_delta_c:
        found.append(
            Observation(
                code="MEASURED_LOW_AIR_DELTA",
                message=f"Dönüş ile besleme havası arasındaki fark ortalama {_decimal(round(delta, 1))} °C "
                f"(örnek alt sınır {_decimal(p.min_air_delta_c)} °C); hava soğutulmuyor olabilir ya da iki "
                "sensör aynı noktayı ölçüyor. Ölçülmeyen kanallar yüzünden neden belirlenemedi.",
                evidence_ids=(by_metric["air_delta_c"],),
            )
        )
    load = metrics.get("load_increase_kw", (None,))[0]
    capacity = metrics.get("cooling_capacity_use", (None,))[0]
    # Load and capacity explain a rise, not a cold inlet or a missing air difference.
    if heating and capacity is not None and capacity >= p.capacity_use_ratio:
        # The same context the full engine gives (diagnosis.investigate), from measured load.
        found.append(
            Observation(
                code="COOLING_CAPACITY_LIMIT",
                message=capacity_note(capacity),
                evidence_ids=(by_metric["cooling_capacity_use"],),
            )
        )
    if heating and load is not None and load >= p.load_increase_kw:
        found.append(
            Observation(
                code="MEASURED_LOAD_INCREASE",
                message=f"Aynı sürede BT yükü ortalama {_decimal(round(load, 1))} kW arttı; ısınma yük "
                "artışından da kaynaklanabilir.",
                evidence_ids=(by_metric["load_increase_kw"],),
            )
        )
    return tuple(found)


def measured_clear(ctx, metrics, by_metric) -> tuple[Observation, ...]:
    """Engine 0.11.0: the measured channels were checked and showed nothing.

    Only when the rules above ran on them and found nothing; no claim about the channels
    the source does not measure.
    """
    p = ctx.policy
    if not p.partial_clear or "inlet_rise_c" not in metrics:
        return ()
    span = metrics["window_span_s"][0]
    rise, peak = metrics["inlet_rise_c"][0], metrics["inlet_max_c"][0]
    air, evidence = "", (by_metric["inlet_rise_c"], by_metric["inlet_max_c"], by_metric["window_span_s"])
    if "air_delta_c" in metrics:
        # Engine 0.12.0: the return and supply air are checked too, and the report says so.
        air = (
            f" Dönüş ile besleme havası arasındaki fark ortalama {_decimal(round(metrics['air_delta_c'][0], 1))} "
            f"°C (alt sınır {_decimal(p.min_air_delta_c)} °C)."
        )
        evidence += (by_metric["air_delta_c"],)
    return (
        Observation(
            code=PARTIAL_CLEAR,
            message=f"Ölçülen kanallarda belirti yok: giriş sıcaklığı {_duration(span)} pencerede ortalama "
            f"{_decimal(round(rise, 1))} °C değişti, en yüksek {_decimal(round(peak, 1))} °C oldu (eşikler "
            f"{_decimal(p.temperature_rise_c)} °C artış ve {_decimal(p.high_inlet_c)} °C).{air} Ölçülmeyen "
            "kanallar yüzünden tam teşhis yapılamadı.",
            evidence_ids=evidence,
        ),
    )


def window_too_long(span: float, limit: float, by_metric) -> Observation:
    """Engine 0.13.0: a window too long to show a calm result (CALM_WINDOW_TOO_LONG)."""
    hours = span / 3600
    days = f" ({hours / 24:.0f} gün)" if hours >= 48 else ""
    return Observation(
        code="CALM_WINDOW_TOO_LONG",
        message=f'Pencere {_decimal(round(hours, 1))} saat{days}; "belirti yok" sonucu en fazla '
        f"{_decimal(limit / 3600)} saatlik pencereye verilir. Kurallar pencerenin ilk ve son üçte "
        "birini karşılaştırır; bu kadar uzun bir pencerede daha kısa süren bir değişiklik ortalamada "
        "kaybolur. Daha kısa bir dönem ya da daha sık örneklenmiş veri incelenmeli.",
        evidence_ids=(by_metric["window_span_s"],) if "window_span_s" in by_metric else (),
    )


def calm_limits(ctx, metrics, by_metric) -> tuple[Observation, ...]:
    """Engine 0.12.0: a window too short to show a calm result (CALM_WINDOW_TOO_SHORT);
    engine 0.13.0: or too long (CALM_WINDOW_TOO_LONG).

    Nothing found in three seconds proves nothing, and a day's change is lost in a month's
    thirds. The report uses this only where it would otherwise say "clear" or
    PARTIAL_CLEAR; an anomaly is reported whatever the window.
    """
    p = ctx.policy
    span = metrics["window_span_s"][0]
    count = metrics.get("sample_count", (None,))[0]
    short = p.min_clear_span_s is not None and span < p.min_clear_span_s
    few = count is not None and count < p.min_clear_samples
    if p.max_clear_span_s is not None and span > p.max_clear_span_s:
        return (window_too_long(span, p.max_clear_span_s, by_metric),)
    if not (short or few):
        return ()
    needed = " ve ".join(
        part
        for part in (
            f"{_decimal(p.min_clear_span_s)} s" if p.min_clear_span_s is not None else "",
            f"{p.min_clear_samples} örnek" if count is not None else "",
        )
        if part
    )
    shown = f"{span:.0f} s" + (f" ve {count:.0f} örnek" if count is not None else "")
    return (
        Observation(
            code="CALM_WINDOW_TOO_SHORT",
            message=f'Pencere {shown}; "belirti yok" sonucu için en az {needed} gerekir. Kurallar bir '
            "anormallik bulmadı, ama bu kadar kısa bir pencerede bulmaması bir şey göstermez.",
            evidence_ids=tuple(
                by_metric[name] for name in ("window_span_s", "sample_count") if name in by_metric
            ),
        ),
    )


def check_quality(ctx: AnalysisContext) -> QualityResult:
    metrics = quality_metrics(ctx)
    trend = measured_trend_metrics(ctx)
    evidence = evidence_for(ctx, "A02", metrics | trend)
    by_metric = {e.metric: e.evidence_id for e in evidence}
    p = ctx.policy
    checks = (
        ("missing_values", metrics["missing_values"][0] > 0, "Eksik sensör ölçümü var."),
        (
            "out_of_range_values",
            metrics["out_of_range_values"][0] > 0,
            "Ölçüm fiziksel kontrol aralığı dışında.",
        ),
        (
            "air_temperature_order_violations",
            metrics["air_temperature_order_violations"][0] > 0,
            "Dönüş havası üfleme havasından daha soğuk; soğutma modu ve sensör eşlemesi incelenmeli.",
        ),
        ("duplicate_sample_ids", metrics["duplicate_sample_ids"][0] > 0, "Tekrarlanan ölçüm kimliği var."),
        ("non_increasing_timestamps", metrics["non_increasing_timestamps"][0] > 0, "Zaman sırası geçersiz."),
        ("max_gap_s", metrics["max_gap_s"][0] > p.max_gap_s, "Ölçümler arasında veri boşluğu var."),
        ("window_span_s", metrics["window_span_s"][0] > p.max_window_s, "İnceleme penceresi fazla uzun."),
        ("latest_age_s", metrics["latest_age_s"][0] > p.max_age_s, "Son telemetri güncel değil."),
        (
            "latest_age_s",
            metrics["latest_age_s"][0] < -p.future_tolerance_s,
            "Telemetri gelecekte görünüyor.",
        ),
    )
    if "unmeasured_channels" in metrics:
        names = ", ".join(ctx.request.window.unmeasured)
        checks += (
            (
                "unmeasured_channels",
                True,
                f"Kaynak tam fiziksel teşhis için gereken kanalları ölçmüyor ({names}); "
                "bu bir sensör kaybı değil, teşhis kapsamı dışında.",
            ),
        )
    step = metrics.get("temperature_step_c", (None,))[0]
    limit = companion_change_c(p, step)
    change = _decimal(limit)
    if limit > p.unchanged_companion_c:
        change += f" °C (ölçüm adımının {p.unchanged_step_factor:g} katı)"
    else:
        change += " °C"
    for field, _, sensor, companion in UNCHANGED_SENSORS:
        metric = f"{field.removesuffix('_c')}_unchanged_s"
        if metric in metrics and "inlet_constant_s" not in metrics:
            seconds = metrics[metric][0]
            checks += (
                (
                    metric,
                    seconds >= p.max_unchanged_s,
                    f"{sensor} {seconds:.0f} s boyunca hiç değişmedi; aynı sürede {companion} en az "
                    f"{change} değişti. Sensör donmuş olabilir.",
                ),
            )
    if "inlet_constant_s" in metrics:
        # Engine 0.12.0: no reference sensor; the supply air or the whole window decides.
        seconds = metrics.get("inlet_unchanged_s", (0.0,))[0]
        checks += (
            (
                "inlet_unchanged_s",
                seconds >= p.max_unchanged_s,
                f"Giriş sıcaklık sensörü {seconds:.0f} s boyunca hiç değişmedi; aynı sürede besleme "
                f"havası en az {change} değişti. Sensör donmuş olabilir.",
            ),
        )
        constant = metrics["inlet_constant_s"][0]
        value = (
            next(s.inlet_c for s in ctx.request.window.samples if s.inlet_c is not None) if constant else 0.0
        )
        checks += (
            (
                "inlet_constant_s",
                constant >= p.max_unchanged_s and seconds < p.max_unchanged_s,
                f"Giriş sıcaklığı {constant:.0f} s boyunca tek bir değer gösterdi "
                f"({_decimal(round(value, 1))} °C); başka bir sıcaklık kanalıyla doğrulanamadığı için "
                "sensörün çalıştığı bilinmiyor. Sensör donmuş olabilir.",
            ),
        )
    issues = tuple(
        Observation(code=f"QUALITY_{metric.upper()}", message=message, evidence_ids=(by_metric[metric],))
        for metric, failed, message in checks
        if failed
    )
    # Only a source that is otherwise clean: a gap, a frozen sensor or a bad value is
    # reported as such, not read as a temperature trend.
    only_unmeasured = [issue.code for issue in issues] == ["QUALITY_UNMEASURED_CHANNELS"]
    anomalies = measured_anomalies(ctx, metrics | trend, by_metric) if only_unmeasured else ()
    # Only where a calm result is within reach: a usable window ("clear" if A03 finds
    # nothing) or a partial source whose measured inlet shows nothing.
    calm_possible = not issues or (only_unmeasured and "inlet_rise_c" in trend and not anomalies)
    limits = calm_limits(ctx, metrics, by_metric) if calm_possible else ()
    clear = (
        measured_clear(ctx, metrics | trend, by_metric)
        if only_unmeasured and not anomalies and not limits
        else ()
    )
    return QualityResult(
        usable=not issues,
        issues=issues,
        evidence=evidence,
        measured_anomalies=anomalies,
        measured_clear=clear,
        calm_limits=limits,
    )


def _decimal(value: float) -> str:
    """0.5 → "0,5"; float noise such as 1.5000000000000002 is not printed."""
    return f"{round(value, 3):g}".replace(".", ",")
