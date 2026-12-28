"""Whether a room needs light now, with a reason that can be shown to the user.

V1 decides only when the room is dark: once our lamps are on, the light sensor
sees them, so the switch-on decision does not re-evaluate it. The optional
daylight compensation (``daylight``) adjusts the levels of a lit room instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .defaults import DEFAULT_HYSTERESIS


class Reason(StrEnum):
    """Why a room is or is not lit. Values double as translation keys."""

    AUTOMATION_OFF = "automation_off"
    MOTION_OFF = "motion_off"
    NOT_ALLOWED = "not_allowed"
    ABSENCE_PAUSE = "absence_pause"
    NO_PRESENCE = "no_presence"
    NO_TARGET = "no_target"
    BRIGHT_ENOUGH = "bright_enough"
    SUN_HIGH = "sun_high"
    LIGHT_NEEDED = "light_needed"
    WAITING_MOTION = "waiting_motion"
    """Past the wake time, but nobody has moved yet (wake on first motion)."""
    LINKED_ROOM = "linked_room"
    """Nobody here, but a room of the same open space is occupied and lit: dim ambient light."""
    DAYLIGHT = "daylight"
    """Outdoor room: it is not dark outside."""
    OUTSIDE_SCHEDULE = "outside_schedule"
    """Outdoor room lit on a schedule: outside the window."""


@dataclass(frozen=True)
class Decision:
    """Outcome of :func:`decide`."""

    light_needed: bool
    reason: Reason
    measured_lux: float | None = None
    threshold_lux: float | None = None


def decide(  # noqa: PLR0911 - one exit per reason reads best
    *,
    automation_enabled: bool,
    allowed: bool,
    absence_pause: bool,
    presence: bool,
    target_lux: float,
    measured_lux: float | None,
    motion_enabled: bool = True,
    sun_elevation: float | None = None,
    sun_elevation_threshold: float | None = None,
    was_bright_enough: bool = False,
    wake_pending: bool = False,
    hysteresis: float = DEFAULT_HYSTERESIS,
) -> Decision:
    """Decide whether the room needs light.

    Checks, in order: automation switch, motion lighting switch, authorisation (schedule or entity),
    absence pause, presence, wake-up (``wake_pending``: the room still waits for a
    first motion), target, then brightness. Brightness uses
    ``measured_lux`` when a sensor is available, otherwise the sun elevation
    against ``sun_elevation_threshold``.

    ``was_bright_enough`` is True when the previous decision was "bright enough":
    the room must then get darker than ``target * (1 - hysteresis)`` before the
    light comes on, so a level hovering around the target does not toggle it.
    """
    if not automation_enabled:
        return Decision(False, Reason.AUTOMATION_OFF)
    if not motion_enabled:
        return Decision(False, Reason.MOTION_OFF)
    if not allowed:
        return Decision(False, Reason.NOT_ALLOWED)
    if absence_pause:
        return Decision(False, Reason.ABSENCE_PAUSE)
    if not presence:
        return Decision(False, Reason.NO_PRESENCE)
    if wake_pending:
        return Decision(False, Reason.WAITING_MOTION)
    if target_lux <= 0:
        return Decision(False, Reason.NO_TARGET)

    if measured_lux is not None:
        threshold = target_lux * (1 - hysteresis) if was_bright_enough else target_lux
        if measured_lux >= threshold:
            return Decision(False, Reason.BRIGHT_ENOUGH, measured_lux, threshold)
        return Decision(True, Reason.LIGHT_NEEDED, measured_lux, threshold)

    if (
        sun_elevation is not None
        and sun_elevation_threshold is not None
        and sun_elevation >= sun_elevation_threshold
    ):
        return Decision(False, Reason.SUN_HIGH)
    return Decision(True, Reason.LIGHT_NEEDED)


def decide_outdoor(  # noqa: PLR0911 - one exit per reason reads best
    *,
    automation_enabled: bool,
    motion_enabled: bool,
    allowed: bool,
    absence_pause: bool,
    presence: bool,
    uses_presence: bool,
    schedule_active: bool,
    uses_schedule: bool,
    dark: bool,
    measured_lux: float | None = None,
) -> Decision:
    """Decide whether an outdoor room needs light.

    The schedule lights the room whatever the presence, the motion switch, the
    authorisation and the pause while away (it is not presence lighting).
    Detection needs the motion switch, the authorisation and no pause.
    """
    if not automation_enabled:
        return Decision(False, Reason.AUTOMATION_OFF)
    if not dark:
        return Decision(False, Reason.DAYLIGHT, measured_lux)
    if uses_schedule and schedule_active:
        return Decision(True, Reason.LIGHT_NEEDED, measured_lux)
    if not uses_presence or (uses_schedule and not motion_enabled):
        return Decision(False, Reason.OUTSIDE_SCHEDULE, measured_lux)
    if not motion_enabled:
        return Decision(False, Reason.MOTION_OFF)
    if not allowed:
        return Decision(False, Reason.NOT_ALLOWED)
    if absence_pause:
        return Decision(False, Reason.ABSENCE_PAUSE)
    if not presence:
        return Decision(False, Reason.NO_PRESENCE, measured_lux)
    return Decision(True, Reason.LIGHT_NEEDED, measured_lux)
