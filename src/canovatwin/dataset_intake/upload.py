"""A site CSV uploaded from the panel, checked by the same validator as the dataset command.

The upload is analysed as ``declared_external`` telemetry: channels left unmapped are
declared unmeasured, so the quality gate abstains instead of reporting lost sensors.
"""

from datetime import UTC, datetime
from pathlib import PurePosixPath
from statistics import median

from ..analysis.quality import BOUNDS
from ..contracts import SensorSample, TelemetryWindow
from ..coverage import CHANNEL_LABELS
from ..timezones import load_zone
from .models import CHANNEL_UNITS, Channel, IntakeError, UploadMetadata, check_mapping
from .validator import ParsedCSV, parse_csv

# Shown in the panel next to the upload; the API enforces the same numbers.
MAX_UPLOAD_BYTES = 1_000_000
MAX_WINDOW_ROWS = 600
MIN_ROWS = 3
# System audit, finding 5: how far a file may run ahead of the server clock. Clock drift
# of a few minutes passes; a wrong year or time zone (at least 15 minutes) does not.
MAX_FUTURE_S = 300


# Above these medians a "°C" temperature column is far more likely °F (75 °F is a cool
# room). Return air in a hot aisle runs warmer than the cold-aisle sensors.
PLAUSIBLE_MAX_C = {
    "inlet_c": 45.0,
    "reference_inlet_c": 45.0,
    "supply_c": 45.0,
    "return_c": 60.0,
    "ambient_c": 55.0,
}


def _number_tr(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def check_fahrenheit(parsed: ParsedCSV, channels: dict[str, Channel]) -> None:
    """Refuse a °C column whose values read as °F: out of range or implausibly hot as °C,
    and an ordinary room temperature as °F. The message says which unit to pick."""
    for name, channel in channels.items():
        if name not in PLAUSIBLE_MAX_C or channel.unit != "degC":
            continue
        values = [v for row in parsed.rows if (v := row[name]) is not None]
        if not values:
            continue
        middle = median(values)
        as_celsius = (middle - 32) * 5 / 9
        low, high = BOUNDS[name]
        fits_as_f = all(low <= (v - 32) * 5 / 9 <= high for v in values) and 5 <= as_celsius <= 45
        if fits_as_f and (parsed.invalid[name] > 0 or middle > PLAUSIBLE_MAX_C[name]):
            raise IntakeError(
                f"{name} looks like degF",
                f"{CHANNEL_LABELS[name][0].upper()}{CHANNEL_LABELS[name][1:]} sütunu °C seçili ama değerler "
                f"°F olabilir: ortanca {_number_tr(middle)}, en yüksek {_number_tr(max(values))}. °F olarak "
                f"okununca ortanca {_number_tr(as_celsius)} °C. Birimi °F seçip yeniden yükleyin.",
            )


def read_upload(
    data: bytes,
    *,
    timestamp_column: str,
    channels: dict[str, Channel],
    asset_id: str,
    count: int = MAX_WINDOW_ROWS,
    delimiter: str = ",",
    decimal: str = ".",
    timezone: str | None = None,
    file_name: str | None = None,
    latest: datetime | None = None,
) -> tuple[TelemetryWindow, UploadMetadata]:
    """Validate the whole file, then keep its last ``count`` rows (3–600) as one window.

    With ``latest`` (the server clock) a file whose last row is more than MAX_FUTURE_S
    ahead is refused. Returns the window and what the record keeps about the file."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise IntakeError("Upload exceeds 1 MB", "Dosya 1 MB sınırını aşıyor; daha kısa bir dönem seçin.")
    if not MIN_ROWS <= count <= MAX_WINDOW_ROWS:
        raise IntakeError("count must be 3-600", "İncelenecek satır sayısı 3 ile 600 arasında olmalı.")
    zone = None
    if timezone is not None:
        try:
            zone = load_zone(timezone)
        except ValueError:
            raise IntakeError("Unknown time zone", f"Saat dilimi tanınmıyor: {timezone}.") from None
    check_mapping(timestamp_column, channels)
    parsed = parse_csv(data, timestamp_column, channels, delimiter=delimiter, decimal=decimal, zone=zone)
    check_fahrenheit(parsed, channels)
    if latest is not None:
        check_not_ahead(parsed.timestamps[-1], latest)
    first = max(0, len(parsed.rows) - count)
    samples = tuple(
        SensorSample(
            sample_id=f"upload-{index:06d}",
            timestamp=parsed.timestamps[index],
            **({name: None for name in CHANNEL_UNITS} | parsed.rows[index]),
        )
        for index in range(first, len(parsed.rows))
    )
    window = TelemetryWindow(
        source="declared_external",
        asset_id=asset_id,
        samples=samples,
        unmeasured=tuple(name for name in CHANNEL_UNITS if name not in channels),
    )
    metadata = UploadMetadata(
        file_name=file_name,
        total_rows=len(parsed.rows),
        analyzed_rows=len(samples),
        delimiter=delimiter,
        decimal=decimal,
        timezone=timezone,
    )
    return window, metadata


# System audit, finding 10: direction controls make "x\u202egpj.csv" read as "xvsc.jpg".
DIRECTION_CONTROLS = dict.fromkeys(
    map(ord, "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
)


def shown_file_name(name: str | None) -> str | None:
    """The browser's file name as the record keeps it: no direction controls, no folders."""
    if not name:
        return None
    return PurePosixPath(name.translate(DIRECTION_CONTROLS).replace("\\", "/")).name or None


def check_not_ahead(last: datetime, latest: datetime) -> None:
    """Rows are strictly increasing, so the file's last row is its latest."""
    if (last - latest).total_seconds() > MAX_FUTURE_S:
        shown = last.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
        clock = latest.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
        raise IntakeError(
            "Timestamps run ahead of the server clock",
            f"Dosyanın son zaman damgası ({shown}) sunucu saatinden ({clock}) ileride. Dosyadaki"
            " yılı ve saat dilimini kontrol edin; ileri tarihli veri kaydedilmez.",
        )


def upload_window(data: bytes, **options) -> TelemetryWindow:
    """The window alone, for callers that keep no record of the file."""
    return read_upload(data, **options)[0]


def intake_limits(expected_interval_s: float, window: TelemetryWindow) -> dict[str, float]:
    """Gap and window limits for data sampled slower than once a second (as the review command)."""
    span_s = (window.samples[-1].timestamp - window.samples[0].timestamp).total_seconds()
    return {"max_gap_s": max(5.0, expected_interval_s * 1.5), "max_window_s": max(3600.0, span_s + 1)}
