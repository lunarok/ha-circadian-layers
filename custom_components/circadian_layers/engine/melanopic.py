"""Melanopic daylight efficacy ratio (M-DER) and melanopic EDI estimates.

Melanopic EDI (equivalent daylight illuminance, CIE S 026) is the photopic
illuminance at the eye multiplied by the M-DER of the light source. Brown et al.
2022 express their recommendations in melanopic EDI at the eye, while this
integration sets horizontal lux targets, so each layer carries a vertical factor
(see ``defaults.LAYER_VERTICAL_FACTOR``).
"""

from __future__ import annotations

from collections.abc import Mapping

from ._math import interpolate
from .defaults import (
    LAYER_VERTICAL_FACTOR,
    MELANOPIC_DER_AMBER,
    MELANOPIC_DER_WHITE_LED,
    Layer,
)


def melanopic_der(cct_kelvin: float, *, conservative: bool = False, amber: bool = False) -> float:
    """Return the M-DER of a white LED at ``cct_kelvin``.

    ``conservative`` picks the top of the measured range, to be used when the
    result must not exceed a cap. ``amber`` returns the value for amber or red
    light produced by RGB lamps, whatever the CCT.
    """
    if amber:
        typical, high = MELANOPIC_DER_AMBER
        return high if conservative else typical
    column = 2 if conservative else 1
    points = [(row[0], row[column]) for row in MELANOPIC_DER_WHITE_LED]
    return interpolate(points, cct_kelvin)


def eye_illuminance(layer_lux: Mapping[Layer, float]) -> float:
    """Estimate vertical illuminance at the eye from horizontal lux per layer."""
    return sum(lux * LAYER_VERTICAL_FACTOR[layer] for layer, lux in layer_lux.items())


def melanopic_edi(
    layer_lux: Mapping[Layer, float],
    cct_kelvin: float,
    *,
    conservative: bool = False,
) -> float:
    """Estimate melanopic EDI at the eye from horizontal lux per layer."""
    return eye_illuminance(layer_lux) * melanopic_der(cct_kelvin, conservative=conservative)
