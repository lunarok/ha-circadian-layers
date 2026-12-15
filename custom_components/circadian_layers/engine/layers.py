"""Weights of the light layers, following the sun and the evening.

Light comes from above during the day and moves down in the evening:

* sun high: Ceiling dominant (plus the room's Task share);
* sun low and evening: Ambient dominant, Ceiling fading out;
* last minutes before bedtime: Night fading in; night: Night only.

All transitions use smoothstep curves so weights never jump.
"""

from __future__ import annotations

from ._math import clamp, smoothstep
from .defaults import (
    AMBIENT_MIN_SHARE,
    CEILING_MIN_SHARE,
    EVENING_WINDOW_HOURS,
    LAYER_SUN_HIGH,
    LAYER_SUN_LOW,
    NIGHT_LAYER_FADE_IN_HOURS,
    Layer,
    Phase,
)


def evening_factor(phase: Phase, hours_to_bedtime: float) -> float:
    """Return the circadian evening ramp: 0 before bedtime -3 h, 1 at bedtime and at night."""
    if phase is Phase.NIGHT:
        return 1.0
    return smoothstep(EVENING_WINDOW_HOURS, 0.0, hours_to_bedtime)


def layer_weights(
    *,
    phase: Phase,
    sun_elevation: float,
    hours_to_bedtime: float,
    task_share: float = 0.0,
) -> dict[Layer, float]:
    """Return the share of light each layer should produce; shares sum to 1."""
    if phase is Phase.NIGHT:
        return {Layer.CEILING: 0.0, Layer.AMBIENT: 0.0, Layer.TASK: 0.0, Layer.NIGHT: 1.0}

    task_share = clamp(task_share)
    daylight = smoothstep(LAYER_SUN_LOW, LAYER_SUN_HIGH, sun_elevation)
    evening = evening_factor(phase, hours_to_bedtime)
    night = smoothstep(NIGHT_LAYER_FADE_IN_HOURS, 0.0, hours_to_bedtime)

    ceiling = (CEILING_MIN_SHARE + (1 - CEILING_MIN_SHARE) * daylight) * (1 - evening)
    ambient = AMBIENT_MIN_SHARE + (1 - AMBIENT_MIN_SHARE) * (1 - daylight)
    general = ceiling + ambient
    ceiling, ambient = ceiling / general, ambient / general

    awake = 1 - night
    return {
        Layer.CEILING: ceiling * (1 - task_share) * awake,
        Layer.AMBIENT: ambient * (1 - task_share) * awake,
        Layer.TASK: task_share * awake,
        Layer.NIGHT: night,
    }
