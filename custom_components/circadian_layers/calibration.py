"""Light sensors that do not report lux: offset and factor, and the assisted calibration.

Many presence sensors (Tuya TS0601 mmWave, for example) report a "luminance" in
their own units, with a background reading in the dark. The room keeps a linear
correction ``lux = (value - offset) * factor``, fitted on a few points measured
with the room's own lamps and, when the user has one, a phone light meter.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_BRIGHTNESS_PCT,
    ATTR_COLOR_MODE,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_HS_COLOR,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_XY_COLOR,
    ColorMode,
)
from homeassistant.components.light import DOMAIN as LIGHT_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant, State

# Lamp level of each calibration point, in percent (0 = every lamp off).
POINT_LEVELS: tuple[int, ...] = (0, 40, 100)
CALIBRATION_KELVIN = 4000
FIRST_CHANGE_TIMEOUT = 30.0
"""Seconds to wait for the sensor to report after the lamps changed."""
SETTLE_TIME = 5.0
"""Seconds without a new value before a reading is taken as stable."""
POLL_INTERVAL = 1.0
LINEARITY_WARNING_R2 = 0.95


def corrected_lux(value: float, offset: float, factor: float) -> float:
    """Return lux from a raw sensor value, never below zero."""
    return max(0.0, (value - offset) * factor)


@dataclass(frozen=True)
class Fit:
    """A linear correction and how well the points agree with it."""

    offset: float
    factor: float
    r2: float | None
    """Coefficient of determination; None when it means nothing (two points or fewer)."""


class CalibrationError(ValueError):
    """The points cannot give a correction (sensor does not rise with light)."""


def fit(points: list[tuple[float, float | None]]) -> Fit:
    """Fit ``lux = (raw - offset) * factor`` on (raw value, light meter lux) points.

    Without any light meter value on a lit point, only the dark background is
    removed: offset = reading with every lamp off, factor = 1.
    """
    if not points:
        raise CalibrationError("no points")
    measured = [(raw, lux) for raw, lux in points if lux is not None]
    if all(lux is None for _, lux in points[1:]) or len(measured) < 2:
        return Fit(offset=points[0][0], factor=1.0, r2=None)
    n = len(measured)
    mean_x = sum(raw for raw, _ in measured) / n
    mean_y = sum(lux for _, lux in measured) / n
    sxx = sum((raw - mean_x) ** 2 for raw, _ in measured)
    if sxx <= 0:
        raise CalibrationError("sensor did not change")
    sxy = sum((raw - mean_x) * (lux - mean_y) for raw, lux in measured)
    slope = sxy / sxx
    if slope <= 0:
        raise CalibrationError("sensor does not rise with light")
    intercept = mean_y - slope * mean_x
    r2: float | None = None
    if n > 2:
        ss_tot = sum((lux - mean_y) ** 2 for _, lux in measured)
        ss_res = sum((lux - (slope * raw + intercept)) ** 2 for raw, lux in measured)
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    return Fit(offset=-intercept / slope, factor=slope, r2=r2)


# --- lamps and sensor ------------------------------------------------------------


def snapshot(state: State | None) -> dict[str, Any] | None:
    """Return what is needed to put a lamp back as it was."""
    if state is None:
        return None
    if state.state != STATE_ON:
        return {"on": False}
    saved: dict[str, Any] = {"on": True}
    attributes = state.attributes
    if attributes.get(ATTR_BRIGHTNESS) is not None:
        saved[ATTR_BRIGHTNESS] = attributes[ATTR_BRIGHTNESS]
    mode = attributes.get(ATTR_COLOR_MODE)
    if mode == ColorMode.COLOR_TEMP and attributes.get(ATTR_COLOR_TEMP_KELVIN):
        saved[ATTR_COLOR_TEMP_KELVIN] = attributes[ATTR_COLOR_TEMP_KELVIN]
    elif mode == ColorMode.XY and attributes.get(ATTR_XY_COLOR):
        saved[ATTR_XY_COLOR] = attributes[ATTR_XY_COLOR]
    elif mode == ColorMode.HS and attributes.get(ATTR_HS_COLOR):
        saved[ATTR_HS_COLOR] = attributes[ATTR_HS_COLOR]
    return saved


async def async_set_lamps(hass: HomeAssistant, lamps: list[str], level: int) -> None:
    """Switch every lamp off (level 0) or on at a level, neutral white where possible."""
    for lamp in lamps:
        if level <= 0:
            await hass.services.async_call(
                LIGHT_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: lamp}, blocking=True
            )
            continue
        data: dict[str, Any] = {ATTR_ENTITY_ID: lamp, ATTR_BRIGHTNESS_PCT: level}
        state = hass.states.get(lamp)
        modes = state.attributes.get(ATTR_SUPPORTED_COLOR_MODES) or () if state else ()
        if ColorMode.COLOR_TEMP in modes:
            data[ATTR_COLOR_TEMP_KELVIN] = CALIBRATION_KELVIN
        await hass.services.async_call(LIGHT_DOMAIN, SERVICE_TURN_ON, data, blocking=True)


async def async_restore_lamps(hass: HomeAssistant, saved: dict[str, dict[str, Any] | None]) -> None:
    """Put the lamps back as they were before the calibration."""
    for lamp, before in saved.items():
        if before is None:
            continue
        if not before["on"]:
            await hass.services.async_call(
                LIGHT_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: lamp}, blocking=True
            )
            continue
        data = {ATTR_ENTITY_ID: lamp, **{k: v for k, v in before.items() if k != "on"}}
        await hass.services.async_call(LIGHT_DOMAIN, SERVICE_TURN_ON, data, blocking=True)


def _reading(hass: HomeAssistant, sensor: str) -> tuple[float | None, float]:
    state = hass.states.get(sensor)
    if state is None:
        return None, 0.0
    try:
        value = float(state.state)
    except ValueError:
        value = None
    return value, state.last_updated.timestamp()


async def async_stable_reading(hass: HomeAssistant, sensor: str, since: float) -> float | None:
    """Wait for the sensor to report after ``since`` and settle; return its value.

    Some sensors only report changes above a threshold: when nothing comes
    within the timeout, the current value is taken as it is.
    """
    deadline = time.monotonic() + FIRST_CHANGE_TIMEOUT
    value, updated = _reading(hass, sensor)
    while updated < since and time.monotonic() < deadline:
        await asyncio.sleep(POLL_INTERVAL)
        value, updated = _reading(hass, sensor)
    quiet_since = time.monotonic()
    last = updated
    while time.monotonic() - quiet_since < SETTLE_TIME:
        await asyncio.sleep(POLL_INTERVAL)
        value, updated = _reading(hass, sensor)
        if updated != last:
            last = updated
            quiet_since = time.monotonic()
    return value
