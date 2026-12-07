"""Outdoor rooms: garden, terrace, front of the house, parking.

Outside, the circadian curve and the melanopic EDI do not apply. An outdoor
room gets a fixed level and a fixed colour temperature, and is only lit when it
is dark:

* dark: the light sensor below ``dark_lux`` (it must then rise above
  ``dark_lux * BRIGHT_RATIO`` to count as daylight again), or, without a
  sensor, the sun below ``DARK_SUN_ELEVATION``;
* trigger: presence (switched on by detection, off after the delay), a daily
  schedule, or both (reduced level in the schedule, full level on detection);
* level: ``level`` of each lamp's output, ``reduced_level`` after
  ``reduced_from`` (until the morning) and in the schedule without detection.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from enum import StrEnum

# PROVISIONAL defaults.
DEFAULT_LEVEL = 0.6
DEFAULT_REDUCED_LEVEL = 0.3
DEFAULT_KELVIN = 2700.0
MIN_KELVIN = 2200.0
MAX_KELVIN = 3000.0
DEFAULT_DARK_LUX = 20.0
BRIGHT_RATIO = 2.5
"""Once dark, daylight comes back above dark_lux x this (20 lx -> 50 lx)."""
DARK_SUN_ELEVATION = -2.0
"""Without a light sensor: dark when the sun is below this elevation, in degrees."""
NOON = time(12, 0)


class OutdoorMode(StrEnum):
    """What switches an outdoor room on (when it is dark)."""

    PRESENCE = "presence"
    SCHEDULE = "schedule"
    PRESENCE_OR_SCHEDULE = "presence_or_schedule"


@dataclass(frozen=True)
class OutdoorSettings:
    """Settings of an outdoor room."""

    mode: OutdoorMode = OutdoorMode.PRESENCE
    level: float = DEFAULT_LEVEL
    reduced_level: float = DEFAULT_REDUCED_LEVEL
    reduced_from: time | None = None
    """From this time until the morning, the reduced level applies (None: never)."""
    kelvin: float = DEFAULT_KELVIN
    dark_lux: float = DEFAULT_DARK_LUX
    schedule_from: time | None = None
    schedule_until: time | None = None
    """Schedule window; an empty bound means "as soon as it is dark" / "until daylight"."""

    @property
    def uses_presence(self) -> bool:
        """Return True when detection lights the room."""
        return self.mode is not OutdoorMode.SCHEDULE

    @property
    def uses_schedule(self) -> bool:
        """Return True when the schedule lights the room."""
        return self.mode is not OutdoorMode.PRESENCE


def in_window(now: time, start: time, end: time) -> bool:
    """Return True when ``now`` is in [start, end), which may cross midnight.

    ``start == end`` is the whole day.
    """
    if start == end:
        return True
    if start < end:
        return start <= now < end
    return now >= start or now < end


def is_dark(
    *,
    measured_lux: float | None,
    sun_elevation: float,
    was_dark: bool,
    dark_lux: float = DEFAULT_DARK_LUX,
) -> bool:
    """Return True when it is dark enough outside to light."""
    if measured_lux is None:
        return sun_elevation < DARK_SUN_ELEVATION
    if was_dark:
        return measured_lux <= dark_lux * BRIGHT_RATIO
    return measured_lux < dark_lux


def schedule_active(settings: OutdoorSettings, now: time) -> bool:
    """Return True when the schedule asks for light (darkness is checked apart)."""
    if not settings.uses_schedule:
        return False
    return in_window(now, settings.schedule_from or NOON, settings.schedule_until or NOON)


def outdoor_level(settings: OutdoorSettings, now: time, *, presence: bool) -> float:
    """Return the level (0-1 of each lamp's output) for the moment."""
    late = settings.reduced_from is not None and in_window(now, settings.reduced_from, NOON)
    if late:
        return settings.reduced_level
    if settings.mode is OutdoorMode.PRESENCE_OR_SCHEDULE and not presence:
        return settings.reduced_level
    return settings.level
