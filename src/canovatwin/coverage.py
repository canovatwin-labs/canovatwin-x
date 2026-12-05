"""Channel coverage: which fault classes a window's measured channels can and cannot diagnose.

Two conditions decide a physical fault class, and the report names both:

1. The class's own channels. These are the channels its rule and its learned signature
   read (for example fan command and fan feedback for the command/feedback mismatch).
2. This engine's precondition. Physical diagnosis runs only when all eleven channels
   are measured: the signal analysis and the learned classifier read every channel, and
   a source that declares a channel unmeasured is reported as ``insufficient_data``.
   So a class whose own channels are all present is still not diagnosable while any
   other channel is missing. The report says that instead of implying partial support.

Missing-sensor data (F03) and communication loss (F08) come from data quality and
timestamps; they need no particular channel. Coverage is computed from the window
alone: it never changes an analysis result.
"""

from typing import Literal, get_args

from .contracts import Contract, FaultCode, MeasurementChannel, TelemetryWindow

CHANNELS: tuple[str, ...] = get_args(MeasurementChannel)

CHANNEL_LABELS = {
    "inlet_c": "giriş sıcaklığı",
    "reference_inlet_c": "referans giriş sıcaklığı",
    "return_c": "dönüş sıcaklığı",
    "supply_c": "besleme sıcaklığı",
    "ambient_c": "ortam sıcaklığı",
    "humidity_pct": "bağıl nem",
    "fan_command_pct": "fan komutu",
    "fan_feedback_pct": "fan geri bildirimi",
    "airflow_m3s": "hava debisi",
    "it_load_kw": "IT yükü",
    "cooling_kw": "soğutma gücü",
}

FAULT_LABELS = {
    FaultCode.FAN_LOSS: "Fan performans kaybı",
    FaultCode.SENSOR_BIAS: "Sensör sapması",
    FaultCode.SENSOR_MISSING: "Eksik sensör verisi",
    FaultCode.LOAD_SURGE: "IT yükü artışı",
    FaultCode.COOLING_LOSS: "Soğutma kaybı",
    FaultCode.AIRFLOW_RESTRICTION: "Hava akışı kısıtlaması",
    FaultCode.FAN_MISMATCH: "Fan komutu / geri bildirim uyumsuzluğu",
    FaultCode.COMMUNICATION_LOSS: "Haberleşme kaybı",
    FaultCode.CONTROL_OSCILLATION: "Kontrol salınımı",
    FaultCode.COMBINED: "Birleşik arıza",
}

# Channels each class's rule reads (analysis/diagnosis.py and signals.py). An empty
# tuple marks a data-quality class.
FAULT_CHANNELS: dict[FaultCode, tuple[str, ...]] = {
    FaultCode.FAN_LOSS: ("fan_command_pct", "fan_feedback_pct", "airflow_m3s"),
    FaultCode.SENSOR_BIAS: ("inlet_c", "reference_inlet_c"),
    FaultCode.SENSOR_MISSING: (),
    FaultCode.LOAD_SURGE: ("inlet_c", "it_load_kw"),
    FaultCode.COOLING_LOSS: ("airflow_m3s", "cooling_kw"),
    FaultCode.AIRFLOW_RESTRICTION: ("fan_feedback_pct", "airflow_m3s"),
    FaultCode.FAN_MISMATCH: ("fan_command_pct", "fan_feedback_pct"),
    FaultCode.COMMUNICATION_LOSS: (),
    FaultCode.CONTROL_OSCILLATION: ("fan_command_pct", "inlet_c"),
    FaultCode.COMBINED: ("fan_command_pct", "fan_feedback_pct", "airflow_m3s", "cooling_kw"),
}


class ClassCoverage(Contract):
    fault_code: FaultCode
    label: str
    diagnosable: bool
    required: tuple[str, ...]
    missing: tuple[str, ...]
    reason: str


class ChannelCoverage(Contract):
    schema_version: Literal["1.0"] = "1.0"
    measured: tuple[str, ...]
    declared_unmeasured: tuple[str, ...]
    without_values: tuple[str, ...]
    physical_diagnosis: bool
    classes: tuple[ClassCoverage, ...]

    @property
    def diagnosable(self) -> tuple[ClassCoverage, ...]:
        return tuple(item for item in self.classes if item.diagnosable)

    @property
    def not_diagnosable(self) -> tuple[ClassCoverage, ...]:
        return tuple(item for item in self.classes if not item.diagnosable)


def _names(channels) -> str:
    return ", ".join(CHANNEL_LABELS[channel] for channel in channels)


def channel_coverage(window: TelemetryWindow) -> ChannelCoverage:
    declared = tuple(channel for channel in CHANNELS if channel in window.unmeasured)
    empty = tuple(
        channel
        for channel in CHANNELS
        if channel not in declared and all(getattr(s, channel) is None for s in window.samples)
    )
    measured = tuple(channel for channel in CHANNELS if channel not in declared and channel not in empty)
    absent = (*declared, *empty)
    physical = not absent
    classes = []
    for code, required in FAULT_CHANNELS.items():
        missing = tuple(channel for channel in required if channel not in measured)
        if not required:
            diagnosable = bool(measured)
            reason = (
                "Veri kalitesinden ve zaman damgalarından çıkarılır; belirli bir kanal gerektirmez."
                if diagnosable
                else "Hiçbir kanal ölçülmüyor."
            )
        elif missing:
            diagnosable = False
            reason = f"Kuralın okuduğu kanal ölçülmüyor: {_names(missing)}."
        elif not physical:
            diagnosable = False
            reason = (
                "Kuralın kanalları ölçülüyor, ama bu motor sürümü fiziksel teşhis için 11 kanalın "
                f"hepsini istiyor; eksik: {_names(absent)}."
            )
        else:
            diagnosable = True
            reason = "Gereken kanallar ölçülüyor."
        classes.append(
            ClassCoverage(
                fault_code=code,
                label=FAULT_LABELS[code],
                diagnosable=diagnosable,
                required=required,
                missing=missing,
                reason=reason,
            )
        )
    return ChannelCoverage(
        measured=measured,
        declared_unmeasured=declared,
        without_values=empty,
        physical_diagnosis=physical,
        classes=tuple(classes),
    )


def coverage_text(coverage: ChannelCoverage) -> str:
    """Plain Turkish lines for the command line."""
    lines = [
        f"Kanal kapsamı: {len(coverage.measured)}/{len(CHANNELS)} kanal ölçülüyor.",
    ]
    if coverage.declared_unmeasured:
        lines.append(f"  Kaynak ölçmüyor: {_names(coverage.declared_unmeasured)}")
    if coverage.without_values:
        lines.append(f"  Bu pencerede değer yok: {_names(coverage.without_values)}")
    lines.append("Teşhis edilebilen arıza sınıfları:")
    lines.extend(f"  {item.fault_code.value} {item.label}" for item in coverage.diagnosable)
    if not coverage.diagnosable:
        lines.append("  yok")
    lines.append("Teşhis edilemeyen arıza sınıfları:")
    lines.extend(
        f"  {item.fault_code.value} {item.label}: {item.reason}" for item in coverage.not_diagnosable
    )
    if not coverage.not_diagnosable:
        lines.append("  yok")
    return "\n".join(lines)
