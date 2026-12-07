"""Circadian Layers: circadian, lumen-aware lighting per room for Home Assistant.

The coordinator runs the engine for every room and exposes the result as
entities; the light controller applies it to the lamps. The lighting logic
lives in the ``engine`` package, which is pure Python and does not import Home
Assistant.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN
from .controller import LightController
from .coordinator import CircadianCoordinator, runtime_store
from .entity import household_device_fields, room_device_fields
from .lamps import migrate_lamp_subentries
from .repairs import async_delete_all_issues, async_setup_repairs
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .entity import CircadianConfigEntry

PLATFORMS = (Platform.BINARY_SENSOR, Platform.SELECT, Platform.SENSOR, Platform.SWITCH)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services once, whatever the entries."""
    async_setup_services(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: CircadianConfigEntry) -> bool:
    """Move lamp subentries into their rooms (1.1 -> 1.2)."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        migrate_lamp_subentries(hass, entry)
        hass.config_entries.async_update_entry(entry, minor_version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CircadianConfigEntry) -> bool:
    """Set up Circadian Layers from a config entry."""
    coordinator = CircadianCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    _register_devices(hass, entry, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.async_start()
    LightController(hass, coordinator).async_start()
    async_setup_repairs(hass, coordinator)
    entry.async_on_unload(entry.add_update_listener(_async_schedule_reload))
    entry.async_on_unload(lambda: _cancel_pending_reload(hass, entry.entry_id))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CircadianConfigEntry) -> bool:
    """Unload a config entry, saving the runtime state first."""
    await entry.runtime_data.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: CircadianConfigEntry) -> None:
    """Delete the state saved for the entry."""
    await runtime_store(hass, entry.entry_id).async_remove()
    async_delete_all_issues(hass)


# Seconds to wait after the last change before reloading. Editing several rooms or
# lamps in a row (by hand or with a tool) then costs one reload, not one per change:
# each reload briefly makes every entity of the household unavailable.
RELOAD_DELAY = 2.0

_PENDING_RELOAD = "pending_reload"


async def _async_schedule_reload(hass: HomeAssistant, entry: CircadianConfigEntry) -> None:
    """Reload once the settings, rooms or lamps have stopped changing."""
    _cancel_pending_reload(hass, entry.entry_id)
    if RELOAD_DELAY <= 0:
        await hass.config_entries.async_reload(entry.entry_id)
        return
    pending = hass.data.setdefault(DOMAIN, {}).setdefault(_PENDING_RELOAD, {})

    @callback
    def _reload(_now: object) -> None:
        pending.pop(entry.entry_id, None)
        hass.config_entries.async_schedule_reload(entry.entry_id)

    pending[entry.entry_id] = async_call_later(hass, RELOAD_DELAY, _reload)


def _cancel_pending_reload(hass: HomeAssistant, entry_id: str) -> None:
    """Drop a reload still waiting for the entry."""
    pending = hass.data.get(DOMAIN, {}).get(_PENDING_RELOAD, {})
    if cancel := pending.pop(entry_id, None):
        cancel()


def _register_devices(
    hass: HomeAssistant, entry: CircadianConfigEntry, coordinator: CircadianCoordinator
) -> None:
    """One device for the household and one per room, placed in the room's area."""
    registry = dr.async_get(hass)
    registry.async_get_or_create(config_entry_id=entry.entry_id, **household_device_fields(entry))
    areas = ar.async_get(hass)
    for room_id, room in coordinator.rooms.items():
        device = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            config_subentry_id=room_id,
            **room_device_fields(room),
        )
        if device.area_id is None and room.area_id and areas.async_get_area(room.area_id):
            registry.async_update_device(device.id, area_id=room.area_id)
