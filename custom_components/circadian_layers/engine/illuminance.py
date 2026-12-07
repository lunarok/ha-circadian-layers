"""Light level from sensors that do not all report lux, and the fallback chain.

A room reads its own sensor first, then its own fallback (often another room's
sensor), then the household chain (weather station, cloud cover, sun). The
first source that answers with a fresh value is used. Each source converts its
raw value to lux:

* ``linear``: ``lux = (value - offset) * factor``. Covers lux sensors (factor
  1, or a factor measured with a light meter), irradiance in W/m² (about 120 lx
  per W/m² for daylight) and 0-100 % levels (two calibration points);
* ``cloud_cover``: a cloud cover in % combined with the sun elevation;
* ``sun_only``: the clear-sky estimate from the sun elevation alone.

Household chain values are outdoor light: an indoor room multiplies them by its
transmission factor (windows, orientation; 1 to 3 % typically).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

# PROVISIONAL.
CLEAR_SKY_LUX = 128_000.0
"""Clear-sky horizontal illuminance with the sun at the zenith."""
TWILIGHT_LUX = 400.0
"""Illuminance at sunset, falling tenfold every 2 degrees down to -6 degrees."""
CIVIL_TWILIGHT_END = -6.0
DEFAULT_IRRADIANCE_FACTOR = 120.0
"""Lux per W/m² for daylight."""
DEFAULT_CLOUD_ATTENUATION = 0.9
"""Share of daylight a fully overcast sky removes. Kasten-Czeplak use 0.75, which
overestimated a winter overcast sky about fourfold (12 000 lx estimated for
3 200 lx measured at a weather station)."""
DEFAULT_CLOUD_EXPONENT = 3.4
DEFAULT_TRANSMISSION = 0.02
"""Share of the outdoor light that reaches an indoor room."""


class ConversionMode(StrEnum):
    """How a raw value becomes lux. ``lux``, ``irradiance`` and ``percent`` are linear."""

    LUX = "lux"
    IRRADIANCE = "irradiance"
    PERCENT = "percent"
    CLOUD_COVER = "cloud_cover"
    SUN_ONLY = "sun_only"


@dataclass(frozen=True)
class Conversion:
    """Conversion of one sensor's raw value to lux."""

    mode: ConversionMode = ConversionMode.LUX
    offset: float = 0.0
    factor: float = 1.0
    cloud_attenuation: float = DEFAULT_CLOUD_ATTENUATION
    cloud_exponent: float = DEFAULT_CLOUD_EXPONENT

    @classmethod
    def from_percent(cls, lux_at_0: float, lux_at_100: float) -> Conversion:
        """Build the linear conversion of a 0-100 % level from two points."""
        factor = (lux_at_100 - lux_at_0) / 100
        offset = -lux_at_0 / factor if factor else 0.0
        return cls(ConversionMode.PERCENT, offset=offset, factor=factor)

    @property
    def linear(self) -> bool:
        """Return True for the conversions of the form (value - offset) * factor."""
        return self.mode in (ConversionMode.LUX, ConversionMode.IRRADIANCE, ConversionMode.PERCENT)

    @property
    def needs_value(self) -> bool:
        """Return True when the conversion reads the sensor's value (not the sun alone)."""
        return self.mode is not ConversionMode.SUN_ONLY


def clear_sky_lux(sun_elevation: float) -> float:
    """Return the clear-sky horizontal illuminance for a sun elevation in degrees."""
    if sun_elevation < CIVIL_TWILIGHT_END:
        return 0.0
    day = CLEAR_SKY_LUX * math.sin(math.radians(sun_elevation)) if sun_elevation > 0 else 0.0
    twilight = TWILIGHT_LUX * 10 ** (min(sun_elevation, 0.0) / 2)
    return max(day, twilight)


def to_lux(raw: float | None, conversion: Conversion, sun_elevation: float) -> float | None:
    """Convert a raw value to lux (None when the conversion needs a value and has none)."""
    if conversion.mode is ConversionMode.SUN_ONLY:
        return clear_sky_lux(sun_elevation)
    if raw is None:
        return None
    if conversion.mode is ConversionMode.CLOUD_COVER:
        cover = min(max(raw / 100, 0.0), 1.0)
        clear = clear_sky_lux(sun_elevation)
        return clear * (1 - conversion.cloud_attenuation * cover**conversion.cloud_exponent)
    return max(0.0, (raw - conversion.offset) * conversion.factor)
