"""Wake-up of a room: waiting for a first motion, and wake or bed times that change daily.

A room with the "wake on first motion" option does not wake up at its wake time
but at the first motion detected after it, or after a maximum delay. It arms
during its night (between its bedtime and its wake time), so that enabling the
option in the middle of the day does not send the room back to sleep.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import StrEnum


class WakeCause(StrEnum):
    """What woke the room."""

    MOTION = "motion"
    MAX_DELAY = "max_delay"


@dataclass(frozen=True)
class WakeStep:
    """Result of :func:`wake_step`."""

    armed: bool
    """The room has not woken up since its last night (to keep for the next step)."""
    pending: bool = False
    """The wake time has passed and the room still waits for a first motion."""
    cause: WakeCause | None = None
    """Set on the step where the room wakes up."""


def wake_step(
    *,
    armed: bool,
    in_night: bool,
    last_wake: datetime,
    last_motion: datetime | None,
    now: datetime,
    max_delay: timedelta,
) -> WakeStep:
    """Return where a room with the option stands.

    ``last_wake`` is the last occurrence of the room's wake time, ``last_motion``
    the start of its latest detection: one that began before the wake time (the
    sleeper turned over just before) does not wake the room.
    """
    if in_night:
        return WakeStep(armed=True)
    if not armed:
        return WakeStep(armed=False)
    if last_motion is not None and last_motion >= last_wake:
        return WakeStep(armed=False, cause=WakeCause.MOTION)
    if now - last_wake >= max_delay:
        return WakeStep(armed=False, cause=WakeCause.MAX_DELAY)
    return WakeStep(armed=True, pending=True)


def last_occurrence(moment: datetime, at: time) -> datetime:
    """Return the last time it was ``at``, at or before ``moment``."""
    found = moment.replace(hour=at.hour, minute=at.minute, second=at.second, microsecond=0)
    return found - timedelta(days=1) if found > moment else found


def for_a_later_night(value: datetime, other: time, now: datetime) -> bool:
    """Return True when a dated wake time (or bedtime) is not the current one yet.

    A "next alarm" sensor moves on to the next day as soon as the alarm rings: its
    new time only applies from the bedtime (``other``) before it. Likewise, a "next
    bedtime" only applies from the wake time before it.
    """
    return value > now and last_occurrence(value, other) > now
