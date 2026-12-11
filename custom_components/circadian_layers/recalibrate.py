"""The recalibrate service: measure what each lamp adds to the room's own sensor.

Every lamp of the room is switched off, then each lamp alone is put at full
output (neutral white) while the sensor is read. The background (daylight) is
read before and after, and interpolated in between, so a slow change of daylight
during the measurement does not count as lamp light. The lamps are then put
back as they were. The measured shares replace what the room had learned: the
daylight compensation can start at once.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from . import calibration
from .calibration import async_restore_lamps, async_set_lamps, snapshot
from .const import DOMAIN
from .engine.daylight import Sample
from .engine.illuminance import to_lux

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .coordinator import CircadianCoordinator

RELEASE_DELAY = 5.0
"""Seconds the room stays out of the controller after the lamps are put back."""


async def async_recalibrate(
    hass: HomeAssistant, coordinator: CircadianCoordinator, room_id: str
) -> dict[str, float]:
    """Measure each lamp of a room; return its lux at the sensor per 1000 lm."""
    config = coordinator.rooms[room_id]
    sensor = config.illuminance_sensor
    if not sensor or config.outdoor is not None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_own_sensor",
            translation_placeholders={"room": config.title},
        )
    lamps = [
        lamp
        for lamp in config.room.lamps
        if (state := hass.states.get(lamp.lamp_id)) is not None
        and state.state not in ("unavailable", "unknown")
        and lamp.max_lumens > 0
    ]
    if not lamps:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_lamp_to_measure",
            translation_placeholders={"room": config.title},
        )
    conversion = next(
        (conv for entity, rank, conv, _scale in coordinator.sources(config) if rank == 0),
        None,
    )
    ids = [lamp.lamp_id for lamp in config.room.lamps]
    saved = {lamp: snapshot(hass.states.get(lamp)) for lamp in ids}

    def lux(raw: float | None) -> float:
        if raw is None or conversion is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="recalibration_failed",
                translation_placeholders={"room": config.title},
            )
        return to_lux(raw, conversion, 0.0) or 0.0

    async def read(lamp_ids: list[str], level: int) -> float:
        since = time.time()
        await async_set_lamps(hass, lamp_ids, level)
        return lux(await calibration.async_stable_reading(hass, sensor, since))

    coordinator.calibrating.add(room_id)
    try:
        before = await read(ids, 0)
        lit: list[float] = []
        for lamp in lamps:
            lit.append(await read([lamp.lamp_id], 100))
            await async_set_lamps(hass, [lamp.lamp_id], 0)
        after = lux(await calibration.async_stable_reading(hass, sensor, time.time()))
    finally:
        await async_restore_lamps(hass, saved)
        if RELEASE_DELAY > 0:
            hass.loop.call_later(RELEASE_DELAY, coordinator.calibrating.discard, room_id)
        else:
            coordinator.calibrating.discard(room_id)

    now = time.time()
    samples: list[Sample] = []
    result: dict[str, float] = {}
    for index, (lamp, value) in enumerate(zip(lamps, lit, strict=True)):
        background = before + (after - before) * (index + 1) / (len(lamps) + 1)
        added = max(0.0, value - background)
        samples.append(Sample({lamp.lamp_id: lamp.max_lumens}, added, now, measured=True))
        result[lamp.lamp_id] = round(added / lamp.max_lumens * 1000, 2)
    coordinator.set_samples(room_id, samples)
    coordinator.async_save()
    coordinator.async_recompute()
    return result
