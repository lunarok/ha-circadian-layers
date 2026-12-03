"""Conversions between lux, lumens, watts and lamp brightness."""

from __future__ import annotations

from .defaults import DEFAULT_UTILISATION_FACTOR, LAMP_EFFICACY_LM_PER_W

BRIGHTNESS_MAX = 255


def lumens_for_lux(
    lux: float, area_m2: float, utilisation: float = DEFAULT_UTILISATION_FACTOR
) -> float:
    """Return the lumens lamps must emit to reach an average of ``lux`` on ``area_m2``.

    ``utilisation`` is the share of emitted lumens that reaches the working plane
    (walls, ceiling and fixture losses). About 0.5 in a typical room.
    """
    if area_m2 <= 0 or utilisation <= 0:
        raise ValueError("area and utilisation must be positive")
    return max(0.0, lux) * area_m2 / utilisation


def lux_for_lumens(
    lumens: float, area_m2: float, utilisation: float = DEFAULT_UTILISATION_FACTOR
) -> float:
    """Inverse of :func:`lumens_for_lux`."""
    if area_m2 <= 0 or utilisation <= 0:
        raise ValueError("area and utilisation must be positive")
    return max(0.0, lumens) * utilisation / area_m2


def watts_to_lumens(watts: float, lamp_kind: str) -> float:
    """Estimate the lumens of a lamp from its power and kind (see ``LAMP_EFFICACY_LM_PER_W``)."""
    try:
        efficacy = LAMP_EFFICACY_LM_PER_W[lamp_kind]
    except KeyError as err:
        raise ValueError(f"unknown lamp kind: {lamp_kind}") from err
    return max(0.0, watts) * efficacy


def level_to_brightness(level: float, gamma: float = 1.0) -> int:
    """Convert a light output level (0-1 of full lumens) to a Home Assistant brightness.

    Lamps rarely produce lumens proportional to the brightness value. ``gamma``
    models the lamp as ``output = (brightness / 255) ** gamma``; 1.0 is linear.
    Any level above zero gives at least brightness 1, so the lamp stays on.
    """
    if gamma <= 0:
        raise ValueError("gamma must be positive")
    if level <= 0:
        return 0
    level = min(level, 1.0)
    return max(1, round(BRIGHTNESS_MAX * level ** (1.0 / gamma)))


def brightness_to_level(brightness: int, gamma: float = 1.0) -> float:
    """Inverse of :func:`level_to_brightness`."""
    if gamma <= 0:
        raise ValueError("gamma must be positive")
    if brightness <= 0:
        return 0.0
    return (min(brightness, BRIGHTNESS_MAX) / BRIGHTNESS_MAX) ** gamma
