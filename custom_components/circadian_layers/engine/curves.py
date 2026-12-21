"""Room target of the moment: visual lux, colour temperature and circadian cap."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from ._math import countdown_curve, interpolate, smoothstep
from .defaults import (
    DAY_CCT_BY_ELEVATION,
    DUSK_VISUAL_END_ELEVATION,
    DUSK_VISUAL_SHARE,
    DUSK_VISUAL_START_ELEVATION,
    EVENING_VISUAL_RAMP_END_HOURS,
    EVENING_WINDOW_HOURS,
    LAYER_VERTICAL_FACTOR,
    MODERATE_EVENING_CCT_CAP,
    MODERATE_EVENING_EDI_CAP,
    MODERATE_NIGHT_EDI_CAP,
    MORNING_END_ELEVATION,
    NIGHT_CCT,
    STRICT_EVENING_CCT_CAP,
    STRICT_EVENING_EDI_CAP,
    STRICT_NIGHT_EDI_CAP,
    UNCAPPED_EDI,
    Layer,
    Phase,
)
from .melanopic import melanopic_der


@dataclass(frozen=True)
class CircadianProfile:
    """How closely the evening and night follow Brown et al. 2022."""

    name: str
    evening_edi_cap: tuple[tuple[float, float], ...]
    """(hours_before_bedtime, max melanopic EDI) in decreasing hours."""
    evening_cct_cap: tuple[tuple[float, float], ...]
    """(hours_before_bedtime, max kelvin) in decreasing hours."""
    night_edi_cap_sleeping_room: float
    night_edi_cap_other_room: float
    task_exempt: bool
    """When True the Task layer is not limited by the EDI cap."""
    night_cct: float = NIGHT_CCT


MIN_SHIFTED_CCT = 1800.0
"""Lowest colour temperature a warmer evening asks for (lamps clamp to their own range)."""


def shifted(profile: CircadianProfile, kelvin: float) -> CircadianProfile:
    """Return the profile with its evening ceilings and night colour moved by ``kelvin``.

    Negative values make the evening and the night warmer. The point before the
    evening (no ceiling yet) is left alone.
    """
    if not kelvin:
        return profile

    def move(value: float) -> float:
        return max(MIN_SHIFTED_CCT, value + kelvin)

    first, *rest = profile.evening_cct_cap
    return replace(
        profile,
        evening_cct_cap=(first, *((hours, move(value)) for hours, value in rest)),
        night_cct=move(profile.night_cct),
    )


PROFILE_STRICT = CircadianProfile(
    name="strict",
    evening_edi_cap=STRICT_EVENING_EDI_CAP,
    evening_cct_cap=STRICT_EVENING_CCT_CAP,
    night_edi_cap_sleeping_room=STRICT_NIGHT_EDI_CAP[0],
    night_edi_cap_other_room=STRICT_NIGHT_EDI_CAP[1],
    task_exempt=False,
)
PROFILE_MODERATE = CircadianProfile(
    name="moderate",
    evening_edi_cap=MODERATE_EVENING_EDI_CAP,
    evening_cct_cap=MODERATE_EVENING_CCT_CAP,
    night_edi_cap_sleeping_room=MODERATE_NIGHT_EDI_CAP[0],
    night_edi_cap_other_room=MODERATE_NIGHT_EDI_CAP[1],
    task_exempt=True,
)


def custom_profile(
    *,
    evening_edi: float,
    late_edi: float,
    evening_cct: float,
    late_cct: float,
    night_edi_sleeping_room: float,
    night_edi_other_room: float,
    night_cct: float,
    task_exempt: bool,
) -> CircadianProfile:
    """Build a profile from the user's own values, on the moderate profile's shape.

    The cap fades in before bedtime -3 h as in the other profiles, holds
    ``evening_*`` at -3 h, moves to ``late_*`` at -1 h and keeps it until bedtime.
    The colour ceiling never goes below the late value (a warmer evening point
    than the late one would make the light get colder towards bedtime).
    """
    start, evening, late, end = (point[0] for point in MODERATE_EVENING_EDI_CAP)
    first_cct = MODERATE_EVENING_CCT_CAP[0]
    late_cct = min(late_cct, evening_cct)
    return CircadianProfile(
        name="custom",
        evening_edi_cap=(
            (start, UNCAPPED_EDI),
            (evening, evening_edi),
            (late, late_edi),
            (end, late_edi),
        ),
        evening_cct_cap=(first_cct, (evening, evening_cct), (late, late_cct), (end, late_cct)),
        night_edi_cap_sleeping_room=night_edi_sleeping_room,
        night_edi_cap_other_room=night_edi_other_room,
        task_exempt=task_exempt,
        night_cct=night_cct,
    )


@dataclass(frozen=True)
class VisualTargets:
    """Horizontal lux wanted for comfort in a room, by moment."""

    day: float
    evening: float
    night: float | None = None
    """None means no light at night (lights stay off)."""
    morning: float | None = None
    """Target while the sun is still low after the wake-up (None: the day target)."""


MORNING_BLEND_DEGREES = 5.0
"""The morning target fades into the day one over the last degrees of the morning."""


def _morning_weight(phase: Phase, sun_elevation: float | None) -> float:
    """1 in the morning, falling to 0 as the sun reaches the end of the morning."""
    if phase is not Phase.MORNING:
        return 0.0
    if sun_elevation is None:
        return 1.0
    return 1.0 - smoothstep(
        MORNING_END_ELEVATION - MORNING_BLEND_DEGREES, MORNING_END_ELEVATION, sun_elevation
    )


@dataclass(frozen=True)
class RoomTarget:
    """What a room should get right now, before the circadian cap."""

    phase: Phase
    visual_lux: float
    cct_kelvin: float
    edi_cap: float | None
    """Maximum melanopic EDI at the eye, or None when uncapped."""


def day_cct(sun_elevation: float) -> float:
    """Colour temperature that follows the sun during the day."""
    return interpolate(DAY_CCT_BY_ELEVATION, sun_elevation)


def visual_lux(
    phase: Phase,
    hours_to_bedtime: float,
    targets: VisualTargets,
    *,
    sun_elevation: float | None = None,
    sun_rising: bool = True,
) -> float:
    """Comfort target in horizontal lux, moving smoothly from day to evening.

    Two curves lower it: the setting sun (part of the way, see
    ``DUSK_VISUAL_SHARE``) and the approach of bedtime (all the way); the lower
    one wins. The morning is never dimmed by the sun; it has its own target,
    which fades into the day one before the morning ends.
    """
    if phase is Phase.NIGHT:
        return targets.night or 0.0
    if targets.morning is not None:
        weight = _morning_weight(phase, sun_elevation)
        if weight > 0:
            return targets.day + (targets.morning - targets.day) * weight
    progress = 0.0
    if hours_to_bedtime <= EVENING_WINDOW_HOURS:
        progress = smoothstep(EVENING_WINDOW_HOURS, EVENING_VISUAL_RAMP_END_HOURS, hours_to_bedtime)
    if sun_elevation is not None and not sun_rising and phase is not Phase.MORNING:
        dusk = smoothstep(DUSK_VISUAL_START_ELEVATION, DUSK_VISUAL_END_ELEVATION, sun_elevation)
        progress = max(progress, DUSK_VISUAL_SHARE * dusk)
    return targets.day + (targets.evening - targets.day) * progress


def room_target(
    *,
    phase: Phase,
    hours_to_bedtime: float,
    sun_elevation: float,
    targets: VisualTargets,
    profile: CircadianProfile,
    sleeping_room: bool = False,
    need_factor: float = 1.0,
    sun_rising: bool = True,
) -> RoomTarget:
    """Compute the target of the moment for a room.

    ``need_factor`` scales the visual targets for occupants with higher light
    needs; it never raises the circadian cap.
    """
    if phase is Phase.NIGHT:
        cap = (
            profile.night_edi_cap_sleeping_room
            if sleeping_room
            else profile.night_edi_cap_other_room
        )
        return RoomTarget(
            phase=phase,
            visual_lux=visual_lux(phase, hours_to_bedtime, targets) * need_factor,
            cct_kelvin=profile.night_cct,
            edi_cap=cap,
        )

    cct = day_cct(sun_elevation)
    cct_cap = countdown_curve(profile.evening_cct_cap, hours_to_bedtime)
    if cct_cap is not None:
        cct = min(cct, cct_cap)
    return RoomTarget(
        phase=phase,
        visual_lux=visual_lux(
            phase,
            hours_to_bedtime,
            targets,
            sun_elevation=sun_elevation,
            sun_rising=sun_rising,
        )
        * need_factor,
        cct_kelvin=cct,
        edi_cap=countdown_curve(profile.evening_edi_cap, hours_to_bedtime),
    )


@dataclass(frozen=True)
class CappedLux:
    """Horizontal lux per layer after applying the circadian cap."""

    layer_lux: dict[Layer, float]
    edi: float
    """Estimated melanopic EDI at the eye (conservative M-DER), all layers."""
    capped: bool
    """True when the cap lowered at least one layer."""
    scale: float = 1.0
    """Factor applied to the capped layers (1.0 when not capped)."""
    exempt_layers: frozenset[Layer] = field(default_factory=frozenset)


def apply_edi_cap(
    layer_lux: Mapping[Layer, float],
    cct_kelvin: float,
    edi_cap: float | None,
    *,
    task_exempt: bool,
    task_own_share: float = 1.0,
) -> CappedLux:
    """Scale down layers so that the melanopic EDI at the eye stays under ``edi_cap``.

    The estimate uses the conservative M-DER and each layer's vertical factor.
    When ``task_exempt`` is set, the Task layer keeps its lux and the cap applies
    to the other layers only (their own contribution must stay under the cap).
    ``task_own_share`` (0-1) is the part of the Task lux that is the room's own
    task light: only that part is exempt. The rest stands in for other layers
    (for example the Ambient share of a room without Ambient lamps) and stays
    under the cap like the light it replaces.
    """
    mder = melanopic_der(cct_kelvin, conservative=True)
    lux = dict(layer_lux)
    exempt_lux: dict[Layer, float] = {}
    if task_exempt and lux.get(Layer.TASK, 0.0) > 0:
        own = max(0.0, min(1.0, task_own_share))
        exempt_lux[Layer.TASK] = lux[Layer.TASK] * own

    def contribution(layers: Mapping[Layer, float]) -> float:
        return sum(v * LAYER_VERTICAL_FACTOR[k] * mder for k, v in layers.items())

    capped_part = {k: v - exempt_lux.get(k, 0.0) for k, v in lux.items()}
    edi_capped_part = contribution(capped_part)
    scale = 1.0
    if edi_cap is not None and edi_capped_part > edi_cap > 0:
        scale = edi_cap / edi_capped_part
    elif edi_cap is not None and edi_cap <= 0:
        scale = 0.0
    for layer, value in capped_part.items():
        lux[layer] = exempt_lux.get(layer, 0.0) + value * scale
    return CappedLux(
        layer_lux=lux,
        edi=contribution(lux),
        capped=scale < 1.0,
        scale=scale,
        exempt_layers=frozenset(k for k, v in exempt_lux.items() if v > 0),
    )
