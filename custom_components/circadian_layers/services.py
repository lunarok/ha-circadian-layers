"""Services: bedtime, scenes, and lamps given back to automatic or left to the user."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import ALL_PARTS, DOMAIN, PART_BRIGHTNESS, PART_COLOR
from .engine.scenes import Scene
from .recalibrate import async_recalibrate

if TYPE_CHECKING:
    from .coordinator import CircadianCoordinator

SERVICE_BEDTIME = "bedtime"
SERVICE_RESET_MANUAL = "reset_manual"
SERVICE_SET_SCENE = "set_scene"
SERVICE_SET_MANUAL = "set_manual"
SERVICE_RECALIBRATE = "recalibrate"
ATTR_FORGET = "forget"
ATTR_MANUAL = "manual"
ATTR_PARTS = "parts"
ATTR_AT = "at"
ATTR_AREA = "area"
ATTR_SCENE = "scene"

BEDTIME_SCHEMA = vol.Schema({vol.Optional(ATTR_AT): cv.time})
RESET_MANUAL_SCHEMA = vol.Schema({vol.Optional(ATTR_AREA): vol.All(cv.ensure_list, [cv.string])})
SET_SCENE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_AREA): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_SCENE): vol.In([scene.value for scene in Scene]),
    }
)

RECALIBRATE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_AREA): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_FORGET, default=False): cv.boolean,
    }
)

SET_MANUAL_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_ids,
        vol.Optional(ATTR_MANUAL, default=True): cv.boolean,
        vol.Optional(ATTR_PARTS, default=sorted(ALL_PARTS)): vol.All(
            cv.ensure_list, [vol.In([PART_BRIGHTNESS, PART_COLOR])]
        ),
    }
)


def _coordinator(hass: HomeAssistant) -> CircadianCoordinator:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")


async def _async_recalibrate(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Measure each lamp of the rooms, or forget what they learned."""
    coordinator = _coordinator(hass)
    areas = call.data[ATTR_AREA]
    rooms = [
        room_id
        for room_id, c in coordinator.rooms.items()
        if c.area_id in areas and c.outdoor is None
    ]
    if not rooms:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_room")
    result: dict[str, Any] = {}
    for room_id in rooms:
        title = coordinator.rooms[room_id].title
        if call.data[ATTR_FORGET]:
            coordinator.set_samples(room_id, [])
            coordinator.async_save()
            result[title] = {}
            continue
        result[title] = await async_recalibrate(hass, coordinator, room_id)
    coordinator.async_recompute()
    return {"lux_per_1000_lm": result}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's services."""

    async def bedtime(call: ServiceCall) -> None:
        _coordinator(hass).schedule_sleep(call.data.get(ATTR_AT))

    async def reset_manual(call: ServiceCall) -> None:
        coordinator = _coordinator(hass)
        areas = call.data.get(ATTR_AREA)
        rooms = (
            None
            if not areas
            else {room_id for room_id, c in coordinator.rooms.items() if c.area_id in areas}
        )
        coordinator.clear_manual(rooms)
        coordinator.async_recompute()

    async def set_scene(call: ServiceCall) -> None:
        coordinator = _coordinator(hass)
        areas = call.data[ATTR_AREA]
        rooms = [room_id for room_id, c in coordinator.rooms.items() if c.area_id in areas]
        if not rooms:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_room")
        for room_id in rooms:
            coordinator.controls[room_id].scene = Scene(call.data[ATTR_SCENE])
        coordinator.async_recompute()

    async def set_manual(call: ServiceCall) -> None:
        coordinator = _coordinator(hass)
        lamps = {lamp for lamp in call.data[ATTR_ENTITY_ID] if lamp in coordinator.room_of_lamp}
        if not lamps:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_lamp")
        if not call.data[ATTR_MANUAL]:
            coordinator.clear_manual_lamps(lamps)
        else:
            parts = frozenset(call.data[ATTR_PARTS]) or ALL_PARTS
            controller = coordinator.controller
            for lamp in sorted(lamps):
                if controller is not None:
                    controller.dispatcher.cancel(lamp)
                coordinator.set_manual(lamp, parts=parts)
                if PART_BRIGHTNESS in coordinator.parts_of(lamp):
                    coordinator.adopted.discard(lamp)
        coordinator.async_recompute()

    async def recalibrate(call: ServiceCall) -> ServiceResponse:
        return await _async_recalibrate(hass, call)

    hass.services.async_register(
        DOMAIN,
        SERVICE_RECALIBRATE,
        recalibrate,
        schema=RECALIBRATE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(DOMAIN, SERVICE_SET_SCENE, set_scene, schema=SET_SCENE_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SET_MANUAL, set_manual, schema=SET_MANUAL_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_BEDTIME, bedtime, schema=BEDTIME_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_RESET_MANUAL, reset_manual, schema=RESET_MANUAL_SCHEMA
    )
