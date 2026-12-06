"""IANA time zone names for timestamps that a site exports without an offset."""

import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Area/Location names only: no paths, no relative parts, no abbreviations such as "TRT".
TIMEZONE_PATTERN = r"^(UTC|[A-Z][A-Za-z_]+(/[A-Z][A-Za-z0-9_+-]+){1,2})$"


def load_zone(name: str) -> ZoneInfo:
    """The zone, or ValueError if the name is malformed or this system does not know it."""
    if not re.fullmatch(TIMEZONE_PATTERN, name):
        raise ValueError(f"Not an IANA time zone name: {name!r}")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"Unknown time zone: {name!r}") from None
