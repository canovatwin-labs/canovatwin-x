"""A site CSV uploaded from the panel, checked by the same validator as the dataset command.

The upload is analysed as ``declared_external`` telemetry: channels left unmapped are
declared unmeasured, so the quality gate abstains instead of reporting lost sensors.
"""

from ..contracts import SensorSample, TelemetryWindow
from .models import CHANNEL_UNITS, Channel, IntakeError, check_mapping
from .validator import parse_csv

# Shown in the panel next to the upload; the API enforces the same numbers.
MAX_UPLOAD_BYTES = 1_000_000
MAX_WINDOW_ROWS = 600
MIN_ROWS = 3


def upload_window(
    data: bytes,
    *,
    timestamp_column: str,
    channels: dict[str, Channel],
    asset_id: str,
    count: int = MAX_WINDOW_ROWS,
) -> TelemetryWindow:
    """Validate the whole file, then keep its last ``count`` rows (3–600) as one window."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise IntakeError("Upload exceeds 1 MB", "Dosya 1 MB sınırını aşıyor; daha kısa bir dönem seçin.")
    if not MIN_ROWS <= count <= MAX_WINDOW_ROWS:
        raise IntakeError("count must be 3-600", "İncelenecek satır sayısı 3 ile 600 arasında olmalı.")
    check_mapping(timestamp_column, channels)
    parsed = parse_csv(data, timestamp_column, channels)
    first = max(0, len(parsed.rows) - count)
    samples = tuple(
        SensorSample(
            sample_id=f"upload-{index:06d}",
            timestamp=parsed.timestamps[index],
            **({name: None for name in CHANNEL_UNITS} | parsed.rows[index]),
        )
        for index in range(first, len(parsed.rows))
    )
    return TelemetryWindow(
        source="declared_external",
        asset_id=asset_id,
        samples=samples,
        unmeasured=tuple(name for name in CHANNEL_UNITS if name not in channels),
    )


def intake_limits(expected_interval_s: float, window: TelemetryWindow) -> dict[str, float]:
    """Gap and window limits for data sampled slower than once a second (as the review command)."""
    span_s = (window.samples[-1].timestamp - window.samples[0].timestamp).total_seconds()
    return {"max_gap_s": max(5.0, expected_interval_s * 1.5), "max_window_s": max(3600.0, span_s + 1)}
