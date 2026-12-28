"""Circadian phase and position of a moment relative to bedtime and wake time."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time

from .defaults import (
    EVENING_WINDOW_HOURS,
    MORNING_END_ELEVATION,
    WAKE_LATEST_DELAY_HOURS,
    Phase,
)

HOURS_PER_DAY = 24.0


def _hours(moment: time) -> float:
    return moment.hour + moment.minute / 60 + moment.second / 3600


def hours_until(now: datetime | time, target: time) -> float:
    """Return hours from ``now`` until the next occurrence of ``target``, in [0, 24)."""
    current = now.time() if isinstance(now, datetime) else now
    return (_hours(target) - _hours(current)) % HOURS_PER_DAY


def _hours_since(now: datetime | time, moment: time) -> float:
    return (HOURS_PER_DAY - hours_until(now, moment)) % HOURS_PER_DAY


def between_bed_and_wake(now: datetime | time, bedtime: time, wake_time: time) -> bool:
    """Return True from bedtime until the wake time (not the wait for someone up)."""
    return _hours_since(now, bedtime) < hours_until(bedtime, wake_time)


@dataclass(frozen=True)
class CircadianClock:
    """Where a moment sits in the circadian day."""

    phase: Phase
    hours_to_bedtime: float
    """Hours until the next bedtime. 0 at bedtime; meaningless during the night."""
    hours_since_bedtime: float
    """Hours since the last bedtime, in [0, 24)."""


def circadian_clock(
    now: datetime | time,
    *,
    bedtime: time,
    wake_time: time,
    sun_elevation: float,
    sun_rising: bool,
    sleep_mode: bool = False,
    awake: bool = True,
) -> CircadianClock:
    """Return the circadian phase of ``now``.

    * night: from bedtime to the wake-up, or whenever ``sleep_mode`` is on.
      ``wake_time`` is a floor: the night ends at the first presence after it,
      which the caller reports with ``awake`` (True once someone was detected
      after ``wake_time``). Without presence the night still ends
      ``WAKE_LATEST_DELAY_HOURS`` after ``wake_time``;
    * evening: the ``EVENING_WINDOW_HOURS`` before bedtime;
    * morning: after wake time, while the sun is rising and still low;
    * day: the rest.

    Bedtime may be after midnight (for example 00:30).
    """
    to_bed = hours_until(now, bedtime)
    since_bed = _hours_since(now, bedtime)
    night_length = hours_until(bedtime, wake_time)

    still_asleep = not awake and since_bed < night_length + WAKE_LATEST_DELAY_HOURS
    if sleep_mode or since_bed < night_length or still_asleep:
        phase = Phase.NIGHT
    elif to_bed <= EVENING_WINDOW_HOURS:
        phase = Phase.EVENING
    elif sun_rising and sun_elevation < MORNING_END_ELEVATION:
        phase = Phase.MORNING
    else:
        phase = Phase.DAY
    return CircadianClock(phase=phase, hours_to_bedtime=to_bed, hours_since_bedtime=since_bed)
