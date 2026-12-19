"""Match a Landsat overpass (UTC) to a CAMPD operating hour.

CAMPD hours are local *standard* time all year (no daylight saving), and hour
h covers h:00 to h:59.
"""
from datetime import datetime, timedelta, timezone

# Standard-time UTC offsets. Every candidate plant is in the main zone of its
# state; check before adding a plant in a split-zone state (e.g. El Paso, TX).
STANDARD_OFFSET_HOURS = {"TX": -6, "OK": -6, "AZ": -7, "NM": -7, "NV": -8}


def campd_hour(overpass_utc: datetime, state: str) -> tuple[str, int]:
    """Return (ISO date, hour) of the CAMPD record containing the overpass."""
    if overpass_utc.tzinfo is None:
        raise ValueError("overpass_utc must be timezone-aware")
    local = overpass_utc.astimezone(timezone.utc) + timedelta(
        hours=STANDARD_OFFSET_HOURS[state]
    )
    return local.date().isoformat(), local.hour
