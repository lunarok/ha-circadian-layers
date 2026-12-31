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

from .card import async_register_card
from .const import (
    CONF_DAY_LEVEL,
    CONF_EVENING_LEVEL,
    CONF_MORNING_LEVEL,
    CONF_OFF_DELAY,
    DEFAULT_LEVEL_PCT,
    DEFAULT_OFF_DELAY_MIN,
    DOMAIN,
    MAX_LEVEL_PCT,
    MIN_LEVEL_PCT,
    SUBENTRY_ROOM,
)
from .controller import LightController
from .coordinator import CircadianCoordinator, runtime_store
from .entity import household_device_fields, room_device_fields
from .lamps import give_back_lamps, migrate_lamp_subentries, zones_snapshot
from .repairs import async_delete_all_issues, async_setup_repairs
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .entity import CircadianConfigEntry

PLATFORMS = (
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services and the dashboard card once, whatever the entries."""
    async_setup_services(hass)
    await async_register_card(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: CircadianConfigEntry) -> bool:
    """Bring an entry saved by an older version up to date."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        migrate_lamp_subentries(hass, entry)
        hass.config_entries.async_update_entry(entry, minor_version=2)
    if entry.minor_version < 3:
        migrate_room_overrides(hass, entry)
        hass.config_entries.async_update_entry(entry, minor_version=3)
    return True


@callback
def migrate_room_overrides(hass: HomeAssistant, entry: CircadianConfigEntry) -> None:
    """Make room intensities and switch-off delays optional overrides (1.2 -> 1.3).

    Before, a room's evening intensity multiplied the household's and every room
    had its own switch-off delay. Now an empty room value means the household's.
    The lighting stays the same: the morning starts at the day intensity, a room
    evening of 100 % or a delay equal to the default is cleared, and any other
    room evening becomes the product it gave.
    """
    options = dict(entry.options)
    household_evening = float(options.get(CONF_EVENING_LEVEL, DEFAULT_LEVEL_PCT))
    options.setdefault(CONF_MORNING_LEVEL, options.get(CONF_DAY_LEVEL, DEFAULT_LEVEL_PCT))
    options.setdefault(CONF_OFF_DELAY, DEFAULT_OFF_DELAY_MIN)
    hass.config_entries.async_update_entry(entry, options=options)
    for subentry in list(entry.subentries.values()):
        if subentry.subentry_type != SUBENTRY_ROOM:
            continue
        data = dict(subentry.data)
        evening = data.pop(CONF_EVENING_LEVEL, None)
        if evening is not None and float(evening) != DEFAULT_LEVEL_PCT:
            product = household_evening * float(evening) / 100
            data[CONF_EVENING_LEVEL] = round(min(max(product, MIN_LEVEL_PCT), MAX_LEVEL_PCT), 1)
        delay = data.get(CONF_OFF_DELAY)
        if delay is not None and float(delay) == float(options[CONF_OFF_DELAY]):
            del data[CONF_OFF_DELAY]
        if data != subentry.data:
            hass.config_entries.async_update_subentry(entry, subentry, data=data)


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
    if (coordinator := getattr(entry, "runtime_data", None)) is not None:
        before, coordinator.zones = coordinator.zones, zones_snapshot(entry)
        give_back_lamps(hass, entry, before)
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
    """One device for the household and one per room or zone, placed in its area."""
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
