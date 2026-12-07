"""Services: start bedtime now or at a given time, give lamps back to automatic."""

from __future__ import annotations

from typing import TYPE_CHECKING

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .engine.scenes import Scene

if TYPE_CHECKING:
    from .coordinator import CircadianCoordinator

SERVICE_BEDTIME = "bedtime"
SERVICE_RESET_MANUAL = "reset_manual"
SERVICE_SET_SCENE = "set_scene"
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


def _coordinator(hass: HomeAssistant) -> CircadianCoordinator:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")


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

    hass.services.async_register(DOMAIN, SERVICE_SET_SCENE, set_scene, schema=SET_SCENE_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_BEDTIME, bedtime, schema=BEDTIME_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_RESET_MANUAL, reset_manual, schema=RESET_MANUAL_SCHEMA
    )
